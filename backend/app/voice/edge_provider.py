import base64
import io
from typing import Any, Dict, Tuple

import edge_tts

from app.core.languages import normalize_language_code
from app.voice.base import strip_markdown_for_tts

EDGE_VOICE_MAP: Dict[str, Tuple[str, str]] = {
    "te": ("te-IN-ShrutiNeural", "te-IN-MohanNeural"),
    "hi": ("hi-IN-SwaraNeural", "hi-IN-MadhurNeural"),
    "ta": ("ta-IN-PallaviNeural", "ta-IN-ValluvarNeural"),
    "kn": ("kn-IN-SapnaNeural", "kn-IN-GaganNeural"),
    "ml": ("ml-IN-SobhanaNeural", "ml-IN-MidhunNeural"),
    "mr": ("mr-IN-AarohiNeural", "mr-IN-ManoharNeural"),
    "bn": ("bn-IN-TanishaaNeural", "bn-IN-BashkarNeural"),
    "gu": ("gu-IN-DhwaniNeural", "gu-IN-NiranjanNeural"),
    "en": ("en-IN-NeerjaNeural", "en-IN-PrabhatNeural"),
}


def _speed_to_edge_rate(speed: float) -> str:
    pct = int(round((max(0.5, min(2.0, float(speed))) - 1.0) * 100))
    return f"+{pct}%" if pct >= 0 else f"{pct}%"


async def synthesize_with_edge_tts(
    text: str,
    language_code: str = "en",
    voice_gender: str = "female",
    speed: float = 1.0,
) -> Dict[str, Any]:
    """Synthesize natural neural MP3 speech using Microsoft Edge TTS (zero API keys required)."""
    code = normalize_language_code(language_code)
    female_voice, male_voice = EDGE_VOICE_MAP.get(code, EDGE_VOICE_MAP["en"])
    voice = male_voice if voice_gender.lower() == "male" else female_voice

    cleaned = strip_markdown_for_tts(text)
    if not cleaned:
        return {
            "configured": True,
            "provider": "edge_tts",
            "voice": voice,
            "audio_base64": "",
            "mime_type": "audio/mpeg",
            "cleaned_text": "",
        }

    rate = _speed_to_edge_rate(speed)
    communicate = edge_tts.Communicate(cleaned, voice=voice, rate=rate)
    buf = io.BytesIO()
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            buf.write(chunk["data"])

    audio_b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return {
        "configured": True,
        "provider": "edge_tts",
        "voice": voice,
        "audio_base64": audio_b64,
        "mime_type": "audio/mpeg",
        "cleaned_text": cleaned,
    }
