import json
from typing import AsyncIterator, List, Optional
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.ai.rag_engine import (
    build_offline_rag_response,
    generate_concise_title,
    prepare_rag_context,
)
from app.api.v1.conversations import ensure_conversation, get_recent_messages, save_message
from app.core.auth import AuthenticatedUser, verify_supabase_jwt
from app.core.languages import normalize_language_code
from app.providers.llm import LLMProvider, sanitize_error_message

router = APIRouter(prefix="/api/v1/chat", tags=["chat"])


class ChatStreamRequest(BaseModel):
    conversation_id: Optional[str] = None
    message: str
    language: str = "en"
    language_code: Optional[str] = None
    explanation_style: str = "simple"
    document_id: Optional[str] = None
    document_ids: List[str] = Field(default_factory=list)


@router.post("/stream")
async def stream_chat(
    body: ChatStreamRequest,
    user: AuthenticatedUser = Depends(verify_supabase_jwt),
):
    lang = normalize_language_code(body.language_code or body.language)
    req_doc_ids = list(body.document_ids)
    if body.document_id and body.document_id not in req_doc_ids:
        req_doc_ids.append(body.document_id)

    auto_title = generate_concise_title(body.message)
    conv = ensure_conversation(
        conversation_id=body.conversation_id,
        user_id=user.user_id,
        title=auto_title,
        language=lang,
        explanation_style=body.explanation_style,
        document_ids=req_doc_ids,
    )
    conv_id = conv["id"]
    effective_doc_ids = list(dict.fromkeys((conv.get("attached_document_ids") or []) + req_doc_ids))

    # Load prior 10 turns before saving the new user message
    prior_history = get_recent_messages(conv_id, user.user_id, limit=10)
    save_message(
        conversation_id=conv_id,
        user_id=user.user_id,
        role="user",
        content=body.message,
        document_ids=effective_doc_ids,
    )

    llm = LLMProvider()
    rag_ctx = await prepare_rag_context(
        query=body.message,
        user_id=user.user_id,
        document_ids=effective_doc_ids,
        language_code=lang,
        style=body.explanation_style,
        history=prior_history,
        llm=llm,
    )

    async def event_generator() -> AsyncIterator[str]:
        yield f"event: meta\ndata: {json.dumps({'conversation_id': conv_id, 'title': conv['title']})}\n\n"

        full_answer = ""
        if llm.is_configured:
            try:
                async for token in llm.stream_chat(rag_ctx["llm_messages"]):
                    full_answer += token
                    yield f"event: token\ndata: {json.dumps({'text': token})}\n\n"
            except Exception as exc:
                print(f"[REPORTVAANI] LLM stream error ({type(exc).__name__}): {sanitize_error_message(str(exc))}")
                full_answer = ""

        if not full_answer:
            fallback = build_offline_rag_response(
                body.message,
                lang,
                body.explanation_style,
                rag_ctx["chunks"],
                history=prior_history,
            )
            for part in fallback.split(" "):
                chunk_text = part + " "
                full_answer += chunk_text
                yield f"event: token\ndata: {json.dumps({'text': chunk_text})}\n\n"

        full_answer = full_answer.strip()
        save_message(
            conversation_id=conv_id,
            user_id=user.user_id,
            role="assistant",
            content=full_answer,
            citations=rag_ctx["citations"],
            follow_up_chips=rag_ctx["suggested_actions"],
            document_ids=effective_doc_ids,
        )

        yield f"event: cited_pages\ndata: {json.dumps({'cited_pages': rag_ctx['cited_pages'], 'citations': rag_ctx['citations']})}\n\n"
        yield f"event: suggested_actions\ndata: {json.dumps({'suggested_actions': rag_ctx['suggested_actions']})}\n\n"
        yield f"event: show_upload_cta\ndata: {json.dumps({'show_upload_cta': rag_ctx['show_upload_cta']})}\n\n"
        yield f"event: done\ndata: {json.dumps({'conversation_id': conv_id})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")
