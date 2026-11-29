from dataclasses import dataclass
from datetime import datetime, timezone
import json
from typing import Any, Dict, List, Optional
import uuid

from app.core.database import ensure_user_exists, get_db
from app.document_processing.extractor import ExtractedPage
from app.medical.extractor import extract_medical_values_from_pages, to_db_rows
from app.providers.llm import LLMProvider


@dataclass
class DocumentChunk:
    page_number: int
    chunk_index: int
    section_heading: str
    content: str


def chunk_pages(
    pages: List[ExtractedPage],
    chunk_size: int = 800,
    overlap: int = 150,
) -> List[DocumentChunk]:
    """Split extracted pages into overlapping semantic chunks preserving page_number & heading."""
    chunks: List[DocumentChunk] = []
    global_idx = 0

    for page in pages:
        text = (page.text or "").strip()
        if not text:
            continue
        if len(text) <= chunk_size:
            chunks.append(
                DocumentChunk(
                    page_number=page.page_number,
                    chunk_index=global_idx,
                    section_heading=page.section_heading,
                    content=text,
                )
            )
            global_idx += 1
            continue

        start = 0
        step = max(1, chunk_size - overlap)
        while start < len(text):
            end = min(len(text), start + chunk_size)
            piece = text[start:end].strip()
            if piece:
                chunks.append(
                    DocumentChunk(
                        page_number=page.page_number,
                        chunk_index=global_idx,
                        section_heading=page.section_heading,
                        content=piece,
                    )
                )
                global_idx += 1
            if end >= len(text):
                break
            start += step

    return chunks


class LocalDocumentStore:
    """Compatibility helper for tests that call local_doc_store.clear()."""

    def clear(self) -> None:
        with get_db() as conn:
            conn.execute("DELETE FROM document_chunks")
            conn.execute("DELETE FROM document_pages")
            conn.execute("DELETE FROM extracted_medical_values")
            conn.execute("DELETE FROM legal_analyses")
            conn.execute("DELETE FROM documents")


local_doc_store = LocalDocumentStore()


def classify_document_category(pages: List[ExtractedPage]) -> str:
    combined = " ".join(p.text.lower() for p in pages[:3])
    medical_kws = ["hemoglobin", "hb", "wbc", "rbc", "glucose", "hba1c", "cholesterol", "tsh", "creatinine", "patient", "lab", "reference range"]
    legal_kws = ["whereas", "agreement", "landlord", "tenant", "clause", "indemnify", "jurisdiction", "notice", "party", "witness"]
    med_hits = sum(1 for k in medical_kws if k in combined)
    leg_hits = sum(1 for k in legal_kws if k in combined)
    if med_hits >= 2 and med_hits >= leg_hits:
        return "medical"
    if leg_hits >= 2:
        return "legal"
    return "general"


async def index_document(
    *,
    document_id: str,
    user_id: str,
    filename: str,
    file_type: str,
    file_size: int,
    storage_path: str,
    pages: List[ExtractedPage],
    llm: Optional[LLMProvider] = None,
) -> Dict[str, Any]:
    """Chunk, embed, and persist document pages and chunks to local SQLite."""
    llm = llm or LLMProvider()
    chunks = chunk_pages(pages)
    embeddings = await llm.embed_texts([c.content for c in chunks])
    category = classify_document_category(pages)
    now_iso = datetime.now(timezone.utc).isoformat()

    with get_db() as conn:
        ensure_user_exists(conn, user_id)

        existing = conn.execute("SELECT id FROM documents WHERE id = ?", (document_id,)).fetchone()
        if not existing:
            conn.execute(
                """
                INSERT INTO documents (
                    id, user_id, title, filename, file_type, file_size, storage_path,
                    document_type, document_category, page_count, status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'completed', ?, ?)
                """,
                (
                    document_id,
                    user_id,
                    filename,
                    filename,
                    file_type,
                    file_size,
                    storage_path,
                    category,
                    category,
                    len(pages),
                    now_iso,
                    now_iso,
                ),
            )
        else:
            conn.execute(
                """
                UPDATE documents
                SET status = 'completed', page_count = ?, document_type = ?, document_category = ?, updated_at = ?
                WHERE id = ? AND user_id = ?
                """,
                (len(pages), category, category, now_iso, document_id, user_id),
            )

        for p in pages:
            conn.execute(
                """
                INSERT OR REPLACE INTO document_pages (
                    id, document_id, user_id, page_number, extracted_text, ocr_used, extraction_method, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(uuid.uuid4()),
                    document_id,
                    user_id,
                    p.page_number,
                    p.text,
                    1 if p.ocr_used else 0,
                    p.extraction_method,
                    now_iso,
                ),
            )

        for c, emb in zip(chunks, embeddings):
            conn.execute(
                """
                INSERT INTO document_chunks (
                    id, document_id, user_id, page_number, chunk_index, section_heading, content, embedding_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(uuid.uuid4()),
                    document_id,
                    user_id,
                    c.page_number,
                    c.chunk_index,
                    c.section_heading,
                    c.content,
                    json.dumps(emb),
                    now_iso,
                ),
            )

        if category == "medical":
            page_dicts = [{"page_number": p.page_number, "extracted_text": p.text} for p in pages]
            med_vals = extract_medical_values_from_pages(page_dicts, fallback_date=now_iso)
            med_rows = to_db_rows(document_id, user_id, med_vals)
            for mr in med_rows:
                conn.execute(
                    """
                    INSERT INTO extracted_medical_values (
                        id, document_id, user_id, panel_name, test_name, canonical_test_name,
                        value_numeric, value_text, unit, reference_range, status, page_number, report_date, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(uuid.uuid4()),
                        document_id,
                        user_id,
                        mr["panel_name"],
                        mr["test_name"],
                        mr["canonical_test_name"],
                        mr["value_numeric"],
                        mr["value_text"],
                        mr["unit"],
                        mr["reference_range"],
                        mr["status"],
                        mr["page_number"],
                        mr["report_date"],
                        now_iso,
                    ),
                )

    return {
        "document_id": document_id,
        "status": "completed",
        "page_count": len(pages),
        "chunk_count": len(chunks),
        "document_category": category,
    }
