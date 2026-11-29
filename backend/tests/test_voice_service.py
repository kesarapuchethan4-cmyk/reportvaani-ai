import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.api.v1.voice import VoiceTTSRequest, voice_status, voice_stt, voice_tts  # noqa: E402
from app.ai.rag_engine import build_offline_rag_response  # noqa: E402
from app.core.auth import AuthenticatedUser  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.voice.base import split_text_for_tts, strip_markdown_for_tts  # noqa: E402
from app.voice.bhashini_provider import BhashiniSpeechProvider  # noqa: E402
from app.voice.sarvam_provider import SarvamSpeechProvider  # noqa: E402
from fastapi import HTTPException, UploadFile  # noqa: E402
import io  # noqa: E402
import pytest  # noqa: E402


def _run_coro(coro):
    try:
        while True:
            coro.send(None)
    except StopIteration as exc:
        return exc.value


class _MockResponse:
    def __init__(self, data):
        self._data = data

    def raise_for_status(self):
        return None

    def json(self):
        return self._data


def test_voice_fallback_when_keys_unset(monkeypatch):
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    monkeypatch.delenv("BHASHINI_USER_ID", raising=False)
    monkeypatch.delenv("BHASHINI_API_KEY", raising=False)
    monkeypatch.delenv("BHASHINI_ULCA_API_KEY", raising=False)
    get_settings.cache_clear()

    status_resp = _run_coro(voice_status())
    assert status_resp["asr_configured"] is False
    assert status_resp["asr_provider"] == "web_speech_fallback"
    assert status_resp["tts_configured"] is True
    assert status_resp["tts_provider"] == "edge_tts"
    assert status_resp["fallback"] == "web_speech"

    user = AuthenticatedUser(user_id="u-voice-1")
    stt_resp = _run_coro(
        voice_stt(file=UploadFile(filename="a.webm", file=io.BytesIO(b"123")), language_code="te", _user=user)
    )
    assert stt_resp.status_code == 503

    async def _fake_edge_tts(text, language_code="en", voice_gender="female", speed=1.0):
        return {
            "configured": True,
            "provider": "edge_tts",
            "voice": "te-IN-ShrutiNeural",
            "audio_base64": "TVAz",
            "mime_type": "audio/mpeg",
            "cleaned_text": text,
        }

    monkeypatch.setattr("app.api.v1.voice.synthesize_with_edge_tts", _fake_edge_tts)
    user = AuthenticatedUser(user_id="u-voice-1")
    tts_resp = _run_coro(
        voice_tts(VoiceTTSRequest(text="### **Hemoglobin** is `13.5` [Page 1]", language_code="te"), user)
    )
    assert tts_resp["provider"] == "edge_tts"
    assert tts_resp["audio_base64"] == "TVAz"
    assert "#" not in tts_resp["cleaned_text"]
    assert "*" not in tts_resp["cleaned_text"]
    assert "`" not in tts_resp["cleaned_text"]
    assert "Page 1" in tts_resp["cleaned_text"]
    get_settings.cache_clear()


def test_markdown_stripping_and_sentence_splitting():
    md = "### Summary\n**Hemoglobin** is `12.5 g/dL` on [Page 2].\n- Drink *plenty* of water."
    cleaned = strip_markdown_for_tts(md)
    assert "#" not in cleaned
    assert "*" not in cleaned
    assert "`" not in cleaned
    assert "Page 2" in cleaned

    long_text = ("Your report shows normal values. " * 110).strip()
    assert len(long_text) > 2500
    chunks = split_text_for_tts(long_text, max_chars=2400)
    assert len(chunks) >= 2
    assert all(len(c) <= 2400 for c in chunks)


def test_sarvam_provider_mocked_http(monkeypatch):
    calls = []

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, **kwargs):
            calls.append((url, kwargs))
            if "speech-to-text" in url:
                return _MockResponse({"transcript": "నాకు జ్వరం ఉంది", "confidence": 0.98})
            return _MockResponse({"audios": ["UklGRg=="]})

    monkeypatch.setattr("app.voice.sarvam_provider.httpx.AsyncClient", _FakeClient)
    provider = SarvamSpeechProvider(api_key="test-sarvam-key")

    stt = _run_coro(provider.transcribe(b"RIFF", "audio/wav", "te"))
    assert stt["provider"] == "sarvam"
    assert stt["transcript"] == "నాకు జ్వరం ఉంది"

    tts = _run_coro(provider.synthesize("**Rest** well.", "te", voice_gender="female", speed=0.75))
    assert tts["provider"] == "sarvam"
    assert tts["audio_base64"] == "UklGRg=="
    assert calls[1][1]["json"]["model"] == "bulbul:v4-flash"


def test_bhashini_two_step_ulca_mocked_http(monkeypatch):
    calls = []

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, **kwargs):
            calls.append((url, kwargs))
            if "getModelsPipeline" in url:
                return _MockResponse(
                    {
                        "pipelineInferenceAPIEndPoint": {
                            "callbackUrl": "https://dhruva-api.bhashini.gov.in/services/inference/pipeline",
                            "inferenceApiKey": {"value": "raw-dhruva-key"},
                        },
                        "pipelineResponseConfig": [{"config": [{"serviceId": "ai4bharat/asr-te"}]}],
                    }
                )
            return _MockResponse(
                {
                    "pipelineResponse": [
                        {
                            "output": [{"source": "fever check"}],
                            "audio": [{"audioContent": "RkFLRQ=="}],
                        }
                    ]
                }
            )

    monkeypatch.setattr("app.voice.bhashini_provider.httpx.AsyncClient", _FakeClient)
    provider = BhashiniSpeechProvider(user_id="uid-1", ulca_api_key="ulca-1")

    stt = _run_coro(provider.transcribe(b"RIFF", "audio/wav", "te"))
    assert stt["provider"] == "bhashini"
    assert stt["transcript"] == "fever check"
    # Verify raw Authorization header without Bearer prefix
    assert calls[1][1]["headers"]["Authorization"] == "raw-dhruva-key"

    tts = _run_coro(provider.synthesize("Take rest.", "te", voice_gender="male"))
    assert tts["provider"] == "bhashini"
    assert tts["audio_base64"] == "RkFLRQ=="


def test_stt_empty_audio_and_provider_failure(monkeypatch):
    user = AuthenticatedUser(user_id="u-voice-err")

    class _FakeUploadFile:
        def __init__(self, payload: bytes):
            self.payload = payload
            self.content_type = "audio/webm"

        async def read(self) -> bytes:
            return self.payload

    class _FailProvider:
        provider_name = "sarvam"

        async def transcribe(self, **_kwargs):
            raise RuntimeError("upstream timeout")

    monkeypatch.setattr("app.api.v1.voice.select_speech_provider", lambda: _FailProvider())

    with pytest.raises(HTTPException) as exc_empty:
        _run_coro(voice_stt(file=_FakeUploadFile(b""), language_code="en", _user=user))
    assert exc_empty.value.status_code == 400

    with pytest.raises(HTTPException) as exc_fail:
        _run_coro(voice_stt(file=_FakeUploadFile(b"audio"), language_code="en", _user=user))
    assert exc_fail.value.status_code == 502


def test_multilingual_offline_provider_disclosure():
    te_doc = build_offline_rag_response("Explain", "te", "simple", [{"page_number": 1, "content": "Hb: 12"}])
    assert "గమనిక" in te_doc
    hi_gen = build_offline_rag_response("I have fever", "hi", "simple", [])
    assert "सूचना" in hi_gen
    en_doc = build_offline_rag_response("Explain", "en", "simple", [{"page_number": 1, "content": "Hb: 12"}])
    assert "unavailable" in en_doc.lower()
