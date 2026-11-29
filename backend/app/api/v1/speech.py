from fastapi import APIRouter, Depends, File, Form, UploadFile
from pydantic import BaseModel

from app.core.auth import AuthenticatedUser, verify_supabase_jwt
from app.providers.speech import SpeechProvider

router = APIRouter(prefix="/api/v1/speech", tags=["speech"])


class TTSRequest(BaseModel):
    text: str
    language: str = "en"
    rate: float = 1.0


@router.get("/capabilities")
async def speech_capabilities():
    provider = SpeechProvider()
    return provider.get_capabilities()


@router.post("/asr")
async def speech_to_text(
    file: UploadFile = File(...),
    language: str = Form("en"),
    _user: AuthenticatedUser = Depends(verify_supabase_jwt),
):
    audio_bytes = await file.read()
    provider = SpeechProvider()
    return await provider.transcribe(audio_bytes, language=language, filename=file.filename or "audio.wav")


@router.post("/tts")
async def text_to_speech(
    body: TTSRequest,
    _user: AuthenticatedUser = Depends(verify_supabase_jwt),
):
    provider = SpeechProvider()
    return await provider.synthesize(body.text, language=body.language, rate=body.rate)
