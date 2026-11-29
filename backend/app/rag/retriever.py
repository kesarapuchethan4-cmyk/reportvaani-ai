import json
import math
from typing import Any, Dict, List, Optional

from app.core.database import get_db
from app.providers.llm import LLMProvider


def _cosine_similarity(a: List[float], b: List[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


async def retrieve_relevant_chunks(
    *,
    query: str,
    user_id: str,
    document_ids: List[str],
    match_count: int = 6,
    llm: Optional[LLMProvider] = None,
) -> List[Dict[str, Any]]:
    """Retrieve top matching document chunks from local SQLite scoped to user_id."""
    if not document_ids:
        return []

    llm = llm or LLMProvider()
    query_vec = (await llm.embed_texts([query]))[0]

    placeholders = ",".join("?" for _ in document_ids)
    with get_db() as conn:
        rows = conn.execute(
            f"""
            SELECT dc.document_id, d.title AS document_title, dc.page_number,
                   dc.chunk_index, dc.section_heading, dc.content, dc.embedding_json
            FROM document_chunks dc
            JOIN documents d ON d.id = dc.document_id
            WHERE dc.user_id = ? AND dc.document_id IN ({placeholders})
            """,
            [user_id, *document_ids],
        ).fetchall()

    candidates: List[Dict[str, Any]] = []
    for r in rows:
        emb = json.loads(r["embedding_json"] or "[]")
        sim = _cosine_similarity(query_vec, emb)
        candidates.append(
            {
                "document_id": r["document_id"],
                "document_title": r["document_title"] or "Document",
                "page_number": r["page_number"],
                "chunk_index": r["chunk_index"],
                "section_heading": r["section_heading"] or "",
                "content": r["content"],
                "similarity": sim,
            }
        )
    candidates.sort(key=lambda x: x["similarity"], reverse=True)
    return candidates[:match_count]


def get_full_document_pages(
    *,
    user_id: str,
    document_ids: List[str],
    max_pages: int = 8,
) -> List[Dict[str, Any]]:
    """Load full extracted pages for attached documents so Gemini can reason over the entire document."""
    if not document_ids:
        return []

    placeholders = ",".join("?" for _ in document_ids)
    with get_db() as conn:
        rows = conn.execute(
            f"""
            SELECT dp.document_id, d.title AS document_title, dp.page_number, dp.extracted_text
            FROM document_pages dp
            JOIN documents d ON d.id = dp.document_id
            WHERE dp.user_id = ? AND dp.document_id IN ({placeholders})
            ORDER BY dp.document_id, dp.page_number ASC
            LIMIT ?
            """,
            [user_id, *document_ids, max_pages],
        ).fetchall()

    return [
        {
            "document_id": r["document_id"],
            "document_title": r["document_title"] or "Document",
            "page_number": r["page_number"],
            "content": r["extracted_text"] or "",
        }
        for r in rows
        if (r["extracted_text"] or "").strip()
    ]
