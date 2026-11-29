from datetime import datetime, timezone
import json
from typing import Any, Dict, List, Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.core.auth import AuthenticatedUser, verify_local_jwt
from app.core.database import ensure_user_exists, get_db

router = APIRouter(prefix="/api/v1/conversations", tags=["conversations"])


class LocalConversationStore:
    """Compatibility helper for tests that call local_conv_store.clear()."""

    def clear(self) -> None:
        with get_db() as conn:
            conn.execute("DELETE FROM messages")
            conn.execute("DELETE FROM conversations")


local_conv_store = LocalConversationStore()


class ConversationCreate(BaseModel):
    title: str = "New Conversation"
    language: str = "en"
    language_code: Optional[str] = None
    explanation_style: str = "simple"
    document_id: Optional[str] = None
    attached_document_ids: List[str] = Field(default_factory=list)


class ConversationUpdate(BaseModel):
    title: Optional[str] = None
    language: Optional[str] = None
    explanation_style: Optional[str] = None
    attached_document_ids: Optional[List[str]] = None


def _conv_row_to_dict(row) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "user_id": row["user_id"],
        "title": row["title"],
        "language": row["language"],
        "explanation_style": row["explanation_style"],
        "attached_document_ids": json.loads(row["attached_document_ids_json"] or "[]"),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def _msg_row_to_dict(row) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "conversation_id": row["conversation_id"],
        "user_id": row["user_id"],
        "role": row["role"],
        "content": row["content"],
        "citations": json.loads(row["citations_json"] or "[]"),
        "follow_up_chips": json.loads(row["follow_up_chips_json"] or "[]"),
        "document_ids": json.loads(row["document_ids_json"] or "[]"),
        "created_at": row["created_at"],
    }


def ensure_conversation(
    *,
    conversation_id: Optional[str],
    user_id: str,
    title: str = "New Conversation",
    language: str = "en",
    explanation_style: str = "simple",
    document_ids: Optional[List[str]] = None,
) -> Dict[str, Any]:
    now_iso = datetime.now(timezone.utc).isoformat()
    doc_ids = document_ids or []

    with get_db() as conn:
        ensure_user_exists(conn, user_id)
        if conversation_id:
            existing = conn.execute(
                "SELECT * FROM conversations WHERE id = ? AND user_id = ?",
                (conversation_id, user_id),
            ).fetchone()
            if existing:
                return _conv_row_to_dict(existing)

        new_id = conversation_id or str(uuid.uuid4())
        clean_title = title[:80] if title else "New Conversation"
        conn.execute(
            """
            INSERT INTO conversations (
                id, user_id, title, language, explanation_style, attached_document_ids_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (new_id, user_id, clean_title, language, explanation_style, json.dumps(doc_ids), now_iso, now_iso),
        )
        return {
            "id": new_id,
            "user_id": user_id,
            "title": clean_title,
            "language": language,
            "explanation_style": explanation_style,
            "attached_document_ids": doc_ids,
            "created_at": now_iso,
            "updated_at": now_iso,
        }


def save_message(
    *,
    conversation_id: str,
    user_id: str,
    role: str,
    content: str,
    citations: Optional[List[Dict[str, Any]]] = None,
    follow_up_chips: Optional[List[str]] = None,
    document_ids: Optional[List[str]] = None,
) -> Dict[str, Any]:
    now_iso = datetime.now(timezone.utc).isoformat()
    msg_id = str(uuid.uuid4())
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO messages (
                id, conversation_id, user_id, role, content, citations_json, follow_up_chips_json, document_ids_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                msg_id,
                conversation_id,
                user_id,
                role,
                content,
                json.dumps(citations or []),
                json.dumps(follow_up_chips or []),
                json.dumps(document_ids or []),
                now_iso,
            ),
        )
        conn.execute(
            "UPDATE conversations SET updated_at = ? WHERE id = ? AND user_id = ?",
            (now_iso, conversation_id, user_id),
        )
    return {
        "id": msg_id,
        "conversation_id": conversation_id,
        "user_id": user_id,
        "role": role,
        "content": content,
        "citations": citations or [],
        "follow_up_chips": follow_up_chips or [],
        "document_ids": document_ids or [],
        "created_at": now_iso,
    }


def get_recent_messages(conversation_id: str, user_id: str, limit: int = 10) -> List[Dict[str, Any]]:
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT * FROM messages
            WHERE conversation_id = ? AND user_id = ?
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (conversation_id, user_id, limit),
        ).fetchall()
    result = [_msg_row_to_dict(r) for r in rows]
    result.reverse()
    return result


@router.get("")
async def list_conversations(user: AuthenticatedUser = Depends(verify_local_jwt)):
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM conversations WHERE user_id = ? ORDER BY updated_at DESC",
            (user.user_id,),
        ).fetchall()
    return {"conversations": [_conv_row_to_dict(r) for r in rows]}


@router.post("")
async def create_conversation(
    body: ConversationCreate,
    user: AuthenticatedUser = Depends(verify_local_jwt),
):
    doc_ids = list(body.attached_document_ids)
    if body.document_id and body.document_id not in doc_ids:
        doc_ids.append(body.document_id)
    conv = ensure_conversation(
        conversation_id=None,
        user_id=user.user_id,
        title=body.title,
        language=body.language_code or body.language,
        explanation_style=body.explanation_style,
        document_ids=doc_ids,
    )
    return {"conversation": conv}


@router.patch("/{conversation_id}")
async def update_conversation(
    conversation_id: str,
    body: ConversationUpdate,
    user: AuthenticatedUser = Depends(verify_local_jwt),
):
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        existing = conn.execute(
            "SELECT * FROM conversations WHERE id = ? AND user_id = ?",
            (conversation_id, user.user_id),
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

        title = body.title if body.title is not None else existing["title"]
        lang = body.language if body.language is not None else existing["language"]
        style = body.explanation_style if body.explanation_style is not None else existing["explanation_style"]
        doc_ids_json = (
            json.dumps(body.attached_document_ids)
            if body.attached_document_ids is not None
            else existing["attached_document_ids_json"]
        )
        conn.execute(
            """
            UPDATE conversations
            SET title = ?, language = ?, explanation_style = ?, attached_document_ids_json = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (title, lang, style, doc_ids_json, now_iso, conversation_id, user.user_id),
        )
        updated = conn.execute(
            "SELECT * FROM conversations WHERE id = ? AND user_id = ?",
            (conversation_id, user.user_id),
        ).fetchone()
    return {"conversation": _conv_row_to_dict(updated)}


@router.delete("/{conversation_id}")
async def delete_conversation(
    conversation_id: str,
    user: AuthenticatedUser = Depends(verify_local_jwt),
):
    with get_db() as conn:
        existing = conn.execute(
            "SELECT id FROM conversations WHERE id = ? AND user_id = ?",
            (conversation_id, user.user_id),
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
        conn.execute("DELETE FROM conversations WHERE id = ? AND user_id = ?", (conversation_id, user.user_id))
    return {"deleted": True, "id": conversation_id}


@router.get("/{conversation_id}/messages")
async def list_messages(
    conversation_id: str,
    user: AuthenticatedUser = Depends(verify_local_jwt),
):
    with get_db() as conn:
        existing = conn.execute(
            "SELECT id FROM conversations WHERE id = ? AND user_id = ?",
            (conversation_id, user.user_id),
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
        rows = conn.execute(
            "SELECT * FROM messages WHERE conversation_id = ? AND user_id = ? ORDER BY created_at ASC",
            (conversation_id, user.user_id),
        ).fetchall()
    return {"messages": [_msg_row_to_dict(r) for r in rows]}
