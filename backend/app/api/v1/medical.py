from datetime import datetime, timezone
import json
from typing import Any, Dict, List
import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.core.auth import AuthenticatedUser, verify_local_jwt
from app.core.database import ensure_user_exists, get_db
from app.medical.comparator import compare_reports_chronologically
from app.medical.extractor import (
    extract_medical_values_from_pages,
    to_api_dicts,
    to_db_rows,
)

router = APIRouter(prefix="/api/v1/medical", tags=["medical"])


class CompareRequest(BaseModel):
    document_ids: List[str]
    language_code: str = "en"
    explanation_style: str = "simple"


def _load_doc_and_pages(document_id: str, user_id: str):
    with get_db() as conn:
        doc = conn.execute(
            "SELECT * FROM documents WHERE id = ? AND user_id = ?",
            (document_id, user_id),
        ).fetchone()
        if not doc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

        pages = conn.execute(
            """
            SELECT page_number, extracted_text
            FROM document_pages
            WHERE document_id = ? AND user_id = ?
            ORDER BY page_number ASC
            """,
            (document_id, user_id),
        ).fetchall()
    return dict(doc), [dict(p) for p in pages]


@router.post("/extract/{document_id}")
async def extract_medical_panel(
    document_id: str,
    user: AuthenticatedUser = Depends(verify_local_jwt),
):
    doc, pages = _load_doc_and_pages(document_id, user.user_id)
    values = extract_medical_values_from_pages(pages, fallback_date=doc.get("created_at"))
    db_rows = to_db_rows(document_id, user.user_id, values)
    now_iso = datetime.now(timezone.utc).isoformat()

    with get_db() as conn:
        conn.execute(
            "DELETE FROM extracted_medical_values WHERE document_id = ? AND user_id = ?",
            (document_id, user.user_id),
        )
        for mr in db_rows:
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
                    user.user_id,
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

    return {"document_id": document_id, "values": to_api_dicts(values)}


@router.get("/documents/{document_id}/values")
async def get_document_medical_values(
    document_id: str,
    user: AuthenticatedUser = Depends(verify_local_jwt),
):
    doc, pages = _load_doc_and_pages(document_id, user.user_id)
    values = extract_medical_values_from_pages(pages, fallback_date=doc.get("created_at"))
    api_values = to_api_dicts(values)

    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for v in api_values:
        grouped.setdefault(v["panel_name"], []).append(v)

    return {
        "document_id": document_id,
        "title": doc.get("title") or doc.get("filename"),
        "values": api_values,
        "panels": grouped,
    }


@router.post("/compare")
async def compare_reports(
    body: CompareRequest,
    user: AuthenticatedUser = Depends(verify_local_jwt),
):
    if len(body.document_ids) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Select at least 2 documents to compare.",
        )

    reports = []
    for doc_id in body.document_ids:
        doc, pages = _load_doc_and_pages(doc_id, user.user_id)
        values = extract_medical_values_from_pages(pages, fallback_date=doc.get("created_at"))
        reports.append(
            {
                "document_id": doc_id,
                "title": doc.get("title") or doc.get("filename"),
                "report_date": (values[0].report_date if values else doc.get("report_date") or doc.get("created_at", "")[:10]),
                "values": to_api_dicts(values),
            }
        )

    result = compare_reports_chronologically(
        reports,
        language_code=body.language_code,
        explanation_style=body.explanation_style,
    )

    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        ensure_user_exists(conn, user.user_id)
        conn.execute(
            """
            INSERT INTO document_comparisons (
                id, user_id, document_ids_json, language_code, explanation_style,
                comparisons_json, warnings_json, summary, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid.uuid4()),
                user.user_id,
                json.dumps(body.document_ids),
                body.language_code,
                body.explanation_style,
                json.dumps(result["comparisons"]),
                json.dumps(result["warnings"]),
                result["summary"],
                now_iso,
            ),
        )

    return result
