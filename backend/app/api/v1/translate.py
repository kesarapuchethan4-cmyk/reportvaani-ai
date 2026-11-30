import json
from typing import List
from fastapi import APIRouter
from pydantic import BaseModel

from app.core.languages import get_language_config, normalize_language_code
from app.providers.llm import LLMProvider, sanitize_error_message

router = APIRouter(prefix="/api/v1", tags=["translate"])


class TranslateRequest(BaseModel):
    texts: List[str]
    target_language: str = "en"


@router.post("/translate")
async def translate_texts(body: TranslateRequest):
    """Translate existing chat messages into the target language in pure native script."""
    if not body.texts:
        return {"translations": [], "language": normalize_language_code(body.target_language)}

    code = normalize_language_code(body.target_language)
    lang_cfg = get_language_config(code)
    llm = LLMProvider()

    if not llm.is_configured:
        return {"translations": body.texts, "language": code}

    system_prompt = (
        f"You are a medical & legal translator. Translate each item in the JSON array into natural, warm, "
        f"easy-to-understand {lang_cfg.name_en} ({lang_cfg.native_name}) using {lang_cfg.script_name}. "
        f"Do NOT include English parenthetical translations or raw ### markdown headings. "
        f"Return ONLY a valid JSON array of translated strings in the exact same order and length."
    )
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": json.dumps(body.texts, ensure_ascii=False)},
    ]

    try:
        raw = ""
        async for tok in llm.stream_chat(messages, temperature=0.1):
            raw += tok
        raw = raw.strip()
        if raw.startswith("```"):
            raw = raw.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
        parsed = json.loads(raw)
        if isinstance(parsed, list) and len(parsed) == len(body.texts):
            return {"translations": [str(x) for x in parsed], "language": code}
    except Exception as exc:
        print(f"[REPORTVAANI] Translate error ({type(exc).__name__}): {sanitize_error_message(str(exc))}")

    return {"translations": body.texts, "language": code}
