from typing import Any, Dict, List
import httpx

from app.core.languages import get_language_config
from app.voice.base import SpeechProvider, split_text_for_tts, strip_markdown_for_tts

SARVAM_SPEAKERS = {
    "female": "meera",
    "male": "arvind",
}


class SarvamSpeechProvider(SpeechProvider):
    """Sarvam AI Saaras (ASR) + Bulbul v4 Flash (TTS) adapter."""

    provider_name = "sarvam"

    def __init__(self, api_key: str):
        self.api_key = api_key

    async def transcribe(
        self,
        audio_bytes: bytes,
        mime_type: str,
        language_code: str,
    ) -> Dict[str, Any]:
        lang_cfg = get_language_config(language_code)
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                "https://api.sarvam.ai/speech-to-text",
                headers={"api-subscription-key": self.api_key},
                files={"file": ("audio.wav", audio_bytes, mime_type or "audio/wav")},
                data={"language_code": lang_cfg.speech_locale, "model": "saaras:v1"},
            )
            resp.raise_for_status()
            data = resp.json()
            return {
                "transcript": data.get("transcript", ""),
                "confidence": data.get("confidence", 0.95),
                "provider": self.provider_name,
            }

    async def synthesize(
        self,
        text: str,
        language_code: str,
        voice_gender: str = "female",
        speed: float = 1.0,
    ) -> Dict[str, Any]:
        lang_cfg = get_language_config(language_code)
        cleaned = strip_markdown_for_tts(text)
        chunks = split_text_for_tts(cleaned, max_chars=2400)
        pace = max(0.5, min(2.0, float(speed)))
        speaker = SARVAM_SPEAKERS.get(voice_gender.lower(), "meera")

        audios: List[str] = []
        async with httpx.AsyncClient(timeout=30.0) as client:
            for chunk in chunks:
                resp = await client.post(
                    "https://api.sarvam.ai/text-to-speech",
                    headers={"api-subscription-key": self.api_key},
                    json={
                        "inputs": [chunk],
                        "target_language_code": lang_cfg.speech_locale,
                        "speaker": speaker,
                        "pace": pace,
                        "model": "bulbul:v4-flash",
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                chunk_audios = data.get("audios") or []
                if chunk_audios:
                    audios.append(chunk_audios[0])

        return {
            "audio_base64": audios[0] if audios else "",
            "audio_chunks": audios,
            "mime_type": "audio/wav",
            "provider": self.provider_name,
            "cleaned_text": cleaned,
        }
