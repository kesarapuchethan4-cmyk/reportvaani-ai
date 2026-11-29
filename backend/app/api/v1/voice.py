from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.core.auth import AuthenticatedUser, verify_supabase_jwt
from app.core.config import get_settings
from app.core.languages import SUPPORTED_LANGUAGES, get_language_config, normalize_language_code
from app.voice.base import select_speech_provider, strip_markdown_for_tts
from app.voice.edge_provider import synthesize_with_edge_tts

router = APIRouter(tags=["voice"])


class VoiceTTSRequest(BaseModel):
    text: str
    language_code: str = "en"
    voice_gender: str = "female"
    speed: float = 1.0


@router.get("/api/v1/voice/status")
async def voice_status():
    settings = get_settings()
    provider = select_speech_provider(settings)
    asr_configured = provider is not None
    asr_provider = provider.provider_name if provider is not None else "web_speech_fallback"

    if provider is not None:
        tts_provider = provider.provider_name
        tts_configured = True
    elif settings.speech_provider == "web_speech":
        tts_provider = "web_speech_fallback"
        tts_configured = False
    else:
        tts_provider = "edge_tts"
        tts_configured = True

    return {
        "configured": tts_configured,
        "active_provider": tts_provider,
        "asr_configured": asr_configured,
        "asr_provider": asr_provider,
        "tts_configured": tts_configured,
        "tts_provider": tts_provider,
        "fallback": "web_speech",
        "languages": [
            {"code": l.code, "native_name": l.native_name, "speech_locale": l.speech_locale}
            for l in SUPPORTED_LANGUAGES.values()
        ],
        "voice_genders": ["female", "male"],
    }


@router.post("/api/v1/voice/stt")
async def voice_stt(
    file: UploadFile = File(...),
    language_code: str = Form("en"),
    _user: AuthenticatedUser = Depends(verify_supabase_jwt),
):
    code = normalize_language_code(language_code)
    provider = select_speech_provider()
    if provider is None:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "configured": False,
                "fallback": "web_speech",
                "transcript": "",
                "confidence": 0.0,
                "provider": "web_speech_fallback",
                "detail": "Server speech-to-text is not configured. Please use browser speech recognition.",
            },
        )

    audio_bytes = await file.read()
    if not audio_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Empty audio recording received. Please try speaking again.",
        )

    try:
        return await provider.transcribe(
            audio_bytes=audio_bytes,
            mime_type=file.content_type or "audio/webm",
            language_code=code,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Speech-to-text provider error: {exc}",
        )


async def _run_tts(body: VoiceTTSRequest):
    code = normalize_language_code(body.language_code)
    cleaned = strip_markdown_for_tts(body.text)
    provider = select_speech_provider()
    if provider is not None:
        return await provider.synthesize(
            text=cleaned,
            language_code=code,
            voice_gender=body.voice_gender,
            speed=body.speed,
        )

    try:
        return await synthesize_with_edge_tts(
            text=cleaned,
            language_code=code,
            voice_gender=body.voice_gender,
            speed=body.speed,
        )
    except Exception:
        lang_cfg = get_language_config(code)
        return {
            "configured": False,
            "fallback": "web_speech",
            "provider": "web_speech_fallback",
            "speech_locale": lang_cfg.speech_locale,
            "cleaned_text": cleaned,
            "audio_base64": None,
        }


@router.post("/api/v1/tts")
async def public_tts(body: VoiceTTSRequest):
    return await _run_tts(body)


@router.post("/api/v1/voice/tts")
async def voice_tts(
    body: VoiceTTSRequest,
    _user: AuthenticatedUser = Depends(verify_supabase_jwt),
):
    return await _run_tts(body)
