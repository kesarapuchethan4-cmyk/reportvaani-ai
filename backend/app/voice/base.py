from abc import ABC, abstractmethod
import re
from typing import Any, Dict, List, Optional

from app.core.config import Settings, get_settings


def strip_markdown_for_tts(text: str) -> str:
    """Clean markdown formatting symbols so TTS reads naturally."""
    cleaned = re.sub(r"```[\s\S]*?```", " ", text)
    cleaned = re.sub(r"`([^`]*)`", r"\1", cleaned)
    cleaned = re.sub(r"^#{1,6}\s+", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"\*\*([^*]+)\*\*", r"\1", cleaned)
    cleaned = re.sub(r"\*([^*]+)\*", r"\1", cleaned)
    cleaned = re.sub(r"__([^_]+)__", r"\1", cleaned)
    cleaned = re.sub(r"^\s*[-*•]\s+", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"\[Page\s+(\d+)\]", r"Page \1", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned)
    return cleaned.strip()


def split_text_for_tts(text: str, max_chars: int = 2400) -> List[str]:
    """Split text safely under max_chars at natural sentence boundaries."""
    clean = text.strip()
    if not clean:
        return []
    if len(clean) <= max_chars:
        return [clean]

    sentences = re.split(r"(?<=[.!?।\n])\s+", clean)
    chunks: List[str] = []
    current = ""

    for sent in sentences:
        sent = sent.strip()
        if not sent:
            continue
        if len(sent) > max_chars:
            # Hard-split oversized single sentence at word boundaries
            words = sent.split(" ")
            for w in words:
                if len(current) + len(w) + 1 > max_chars:
                    if current:
                        chunks.append(current.strip())
                    current = w
                else:
                    current = f"{current} {w}".strip()
            continue

        if len(current) + len(sent) + 1 > max_chars:
            if current:
                chunks.append(current.strip())
            current = sent
        else:
            current = f"{current} {sent}".strip()

    if current:
        chunks.append(current.strip())
    return chunks


class SpeechProvider(ABC):
    """Abstract interface for modular ASR and TTS providers."""

    provider_name: str = "base"

    @abstractmethod
    async def transcribe(
        self,
        audio_bytes: bytes,
        mime_type: str,
        language_code: str,
    ) -> Dict[str, Any]:
        """Convert audio bytes into a text transcript."""

    @abstractmethod
    async def synthesize(
        self,
        text: str,
        language_code: str,
        voice_gender: str = "female",
        speed: float = 1.0,
    ) -> Dict[str, Any]:
        """Convert text into synthesized speech audio."""


def select_speech_provider(settings: Optional[Settings] = None) -> Optional[SpeechProvider]:
    """Select active server speech provider from env keys, or None for web_speech fallback."""
    cfg = settings or get_settings()
    if cfg.sarvam_api_key:
        from app.voice.sarvam_provider import SarvamSpeechProvider
        return SarvamSpeechProvider(api_key=cfg.sarvam_api_key)

    bhashini_key = cfg.bhashini_api_key or cfg.bhashini_ulca_api_key
    if cfg.bhashini_user_id and bhashini_key:
        from app.voice.bhashini_provider import BhashiniSpeechProvider
        return BhashiniSpeechProvider(
            user_id=cfg.bhashini_user_id,
            ulca_api_key=bhashini_key,
            inference_api_key=cfg.bhashini_inference_api_key,
        )

    return None
