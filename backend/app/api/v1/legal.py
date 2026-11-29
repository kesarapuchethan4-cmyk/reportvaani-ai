from datetime import datetime, timezone
import json
import uuid
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.v1.medical import _load_doc_and_pages
from app.core.auth import AuthenticatedUser, verify_local_jwt
from app.core.database import get_db
from app.legal.analyzer import analyze_legal_pages

router = APIRouter(prefix="/api/v1/legal", tags=["legal"])


class LegalAnalyzeRequest(BaseModel):
    language_code: str = "en"
    explanation_style: str = "simple"


def _run_legal_analysis(document_id: str, user_id: str, language_code: str, explanation_style: str):
    _, pages = _load_doc_and_pages(document_id, user_id)
    analysis = analyze_legal_pages(
        pages,
        language_code=language_code,
        explanation_style=explanation_style,
    )
    now_iso = datetime.now(timezone.utc).isoformat()

    with get_db() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO legal_analyses (
                id, document_id, user_id, parties_json, dates_deadlines_json,
                obligations_json, clauses_json, disclaimer, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid.uuid4()),
                document_id,
                user_id,
                json.dumps(analysis["parties"]),
                json.dumps(analysis["dates_deadlines"]),
                json.dumps(analysis["obligations"]),
                json.dumps(analysis["clauses"]),
                analysis["disclaimer"],
                now_iso,
            ),
        )

    return {"document_id": document_id, **analysis}


@router.post("/documents/{document_id}/analyze")
async def analyze_legal_document_v2(
    document_id: str,
    body: LegalAnalyzeRequest = LegalAnalyzeRequest(),
    user: AuthenticatedUser = Depends(verify_local_jwt),
):
    return _run_legal_analysis(
        document_id=document_id,
        user_id=user.user_id,
        language_code=body.language_code,
        explanation_style=body.explanation_style,
    )


@router.post("/analyze/{document_id}")
async def analyze_legal_document(
    document_id: str,
    body: LegalAnalyzeRequest = LegalAnalyzeRequest(),
    user: AuthenticatedUser = Depends(verify_local_jwt),
):
    return _run_legal_analysis(
        document_id=document_id,
        user_id=user.user_id,
        language_code=body.language_code,
        explanation_style=body.explanation_style,
    )
