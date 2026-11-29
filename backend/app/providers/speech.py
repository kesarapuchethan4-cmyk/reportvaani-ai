import base64
from typing import Any, Dict, Optional
import httpx

from app.core.config import Settings, get_settings
from app.core.languages import get_language_config
from app.voice.edge_provider import synthesize_with_edge_tts


class SpeechProvider:
    """Modular adapter for Edge TTS, BHASHINI ULCA, Sarvam AI, and Web Speech API fallback."""

    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or get_settings()

    def get_capabilities(self) -> Dict[str, Any]:
        bhashini_ready = bool(self.settings.bhashini_user_id and self.settings.bhashini_ulca_api_key)
        sarvam_ready = bool(self.settings.sarvam_api_key)
        active = self.settings.speech_provider
        if active == "bhashini" and not bhashini_ready:
            active = "edge"
        elif active == "sarvam" and not sarvam_ready:
            active = "edge"

        return {
            "active_provider": active,
            "edge_configured": True,
            "bhashini_configured": bhashini_ready,
            "sarvam_configured": sarvam_ready,
            "web_speech_fallback": True,
        }

    async def transcribe(self, audio_bytes: bytes, language: str, filename: str = "audio.wav") -> Dict[str, Any]:
        lang_cfg = get_language_config(language)
        caps = self.get_capabilities()

        if caps["active_provider"] == "sarvam" and self.settings.sarvam_api_key:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    "https://api.sarvam.ai/speech-to-text",
                    headers={"api-subscription-key": self.settings.sarvam_api_key},
                    files={"file": (filename, audio_bytes, "audio/wav")},
                    data={"language_code": lang_cfg.speech_locale, "model": "saaras:v1"},
                )
                resp.raise_for_status()
                data = resp.json()
                return {"provider": "sarvam", "transcript": data.get("transcript", ""), "language": language}

        if caps["active_provider"] == "bhashini" and self.settings.bhashini_inference_api_key:
            b64_audio = base64.b64encode(audio_bytes).decode("ascii")
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    "https://dhruva-api.bhashini.gov.in/services/inference/pipeline",
                    headers={"Authorization": self.settings.bhashini_inference_api_key},
                    json={
                        "pipelineTasks": [
                            {
                                "taskType": "asr",
                                "config": {"language": {"sourceLanguage": language}},
                            }
                        ],
                        "inputData": {"audio": [{"audioContent": b64_audio}]},
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                transcript = data["pipelineResponse"][0]["output"][0].get("source", "")
                return {"provider": "bhashini", "transcript": transcript, "language": language}

        return {
            "provider": "web_speech",
            "transcript": "",
            "language": language,
            "speech_locale": lang_cfg.speech_locale,
            "message": "Server speech keys are not configured; use client-side Web Speech API.",
        }

    async def synthesize(self, text: str, language: str, rate: float = 1.0) -> Dict[str, Any]:
        lang_cfg = get_language_config(language)
        caps = self.get_capabilities()

        if caps["active_provider"] == "sarvam" and self.settings.sarvam_api_key:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    "https://api.sarvam.ai/text-to-speech",
                    headers={"api-subscription-key": self.settings.sarvam_api_key},
                    json={
                        "inputs": [text[:500]],
                        "target_language_code": lang_cfg.speech_locale,
                        "model": "bulbul:v1",
                        "pace": max(0.75, min(1.25, rate)),
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                audios = data.get("audios") or []
                return {
                    "provider": "sarvam",
                    "audio_base64": audios[0] if audios else "",
                    "mime_type": "audio/wav",
                }

        if caps["active_provider"] == "bhashini" and self.settings.bhashini_inference_api_key:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    "https://dhruva-api.bhashini.gov.in/services/inference/pipeline",
                    headers={"Authorization": self.settings.bhashini_inference_api_key},
                    json={
                        "pipelineTasks": [
                            {
                                "taskType": "tts",
                                "config": {"language": {"sourceLanguage": language}},
                            }
                        ],
                        "inputData": {"input": [{"source": text[:500]}]},
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                audio_b64 = data["pipelineResponse"][0]["audio"][0].get("audioContent", "")
                return {
                    "provider": "bhashini",
                    "audio_base64": audio_b64,
                    "mime_type": "audio/wav",
                }

        if caps["active_provider"] == "edge":
            try:
                return await synthesize_with_edge_tts(
                    text=text,
                    language_code=language,
                    voice_gender="female",
                    speed=rate,
                )
            except Exception:
                pass

        return {
            "provider": "web_speech",
            "audio_base64": None,
            "speech_locale": lang_cfg.speech_locale,
            "rate": max(0.75, min(1.25, rate)),
            "message": "Use client-side Web Speech API speechSynthesis.",
        }
