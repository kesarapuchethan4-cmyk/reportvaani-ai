import json
from typing import Any, Dict, List
import httpx
import pytest

from app.core.config import Settings
from app.providers.llm import (
    EMBEDDING_DIM,
    GeminiProvider,
    LLMAuthError,
    LLMConfigurationError,
    LLMNetworkError,
    LLMProvider,
    LLMRateLimitError,
    LLMTimeoutError,
    OpenAIProvider,
    sanitize_error_message,
    validate_llm_configuration,
)


class _MockResponse:
    def __init__(self, status_code: int = 200, json_data: Any = None, lines: List[str] | None = None):
        self.status_code = status_code
        self._json_data = json_data or {}
        self._lines = lines or []

    def json(self) -> Any:
        return self._json_data

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def aiter_lines(self):
        for line in self._lines:
            yield line


def test_provider_switching_via_settings():
    gemini_llm = LLMProvider(Settings(llm_provider="gemini", gemini_api_key="AIzaFakeKey1234567890"))
    openai_llm = LLMProvider(Settings(llm_provider="openai", openai_api_key="sk-FakeKey1234567890"))

    assert isinstance(gemini_llm.active_provider, GeminiProvider)
    assert gemini_llm.provider_name == "gemini"
    assert gemini_llm.is_configured is True

    assert isinstance(openai_llm.active_provider, OpenAIProvider)
    assert openai_llm.provider_name == "openai"
    assert openai_llm.is_configured is True


def test_invalid_provider_and_missing_key_validation():
    with pytest.raises(LLMConfigurationError):
        LLMProvider(Settings(llm_provider="unknown-provider"))

    missing_gemini = Settings(llm_provider="gemini", gemini_api_key="")
    res = validate_llm_configuration(missing_gemini, strict=False)
    assert res["provider"] == "gemini"
    assert res["configured"] is False
    assert any("GEMINI_API_KEY" in w for w in res["warnings"])

    with pytest.raises(LLMConfigurationError):
        validate_llm_configuration(missing_gemini, strict=True)


@pytest.mark.asyncio
async def test_gemini_generate_stream_and_embeddings(monkeypatch):
    captured: Dict[str, Any] = {}

    class _MockAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def post(self, url: str, headers=None, json=None):
            captured["url"] = url
            captured["headers"] = headers
            captured["json"] = json
            if "embedContent" in url:
                return _MockResponse(200, {"embedding": {"values": [0.25] * 768}})
            return _MockResponse(
                200,
                {"candidates": [{"content": {"parts": [{"text": "Gemini reply in Telugu"}]}}]},
            )

        def stream(self, method: str, url: str, headers=None, json=None):
            sse_lines = [
                'data: {"candidates":[{"content":{"parts":[{"text":"Hello "}]}}]}',
                'data: {"candidates":[{"content":{"parts":[{"text":"from Gemini"}]}}]}',
            ]
            return _MockResponse(200, lines=sse_lines)

    monkeypatch.setattr(httpx, "AsyncClient", _MockAsyncClient)

    settings = Settings(llm_provider="gemini", gemini_api_key="AIzaSecretTestKey999999", gemini_model="gemini-2.5-flash")
    llm = LLMProvider(settings)

    text = await llm.generate_text(
        messages=[{"role": "user", "content": "Explain HbA1c"}],
        system_instruction="Be concise.",
    )
    assert text == "Gemini reply in Telugu"
    assert captured["headers"]["x-goog-api-key"] == "AIzaSecretTestKey999999"
    assert "key=" not in captured["url"]

    streamed = []
    async for tok in llm.stream_chat([{"role": "user", "content": "Hi"}]):
        streamed.append(tok)
    assert "".join(streamed) == "Hello from Gemini"

    vectors = await llm.embed_texts(["Hemoglobin 13.5 g/dL"], raise_on_error=True)
    assert len(vectors) == 1
    assert len(vectors[0]) == EMBEDDING_DIM


@pytest.mark.asyncio
async def test_openai_generate_stream_and_embeddings(monkeypatch):
    captured: Dict[str, Any] = {}

    class _MockAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def post(self, url: str, headers=None, json=None):
            captured["url"] = url
            captured["headers"] = headers
            captured["json"] = json
            if url.endswith("/embeddings"):
                return _MockResponse(200, {"data": [{"embedding": [0.1] * EMBEDDING_DIM}]})
            return _MockResponse(
                200,
                {"choices": [{"message": {"content": "OpenAI reply"}}]},
            )

        def stream(self, method: str, url: str, headers=None, json=None):
            sse_lines = [
                'data: {"choices":[{"delta":{"content":"Hello "}}]}',
                'data: {"choices":[{"delta":{"content":"from OpenAI"}}]}',
                "data: [DONE]",
            ]
            return _MockResponse(200, lines=sse_lines)

    monkeypatch.setattr(httpx, "AsyncClient", _MockAsyncClient)

    settings = Settings(
        llm_provider="openai",
        openai_api_key="sk-SecretOpenAITestKey123456",
        openai_model="gpt-4o-mini",
        openai_embedding_model="text-embedding-3-small",
    )
    llm = LLMProvider(settings)

    text = await llm.generate_text(
        messages=[{"role": "user", "content": "Explain CBC"}],
        system_instruction="Be concise.",
    )
    assert text == "OpenAI reply"
    assert captured["json"]["model"] == "gpt-4o-mini"

    streamed = []
    async for tok in llm.stream_chat([{"role": "user", "content": "Hi"}]):
        streamed.append(tok)
    assert "".join(streamed) == "Hello from OpenAI"

    vectors = await llm.embed_texts(["Platelets 2.5 lakhs"], raise_on_error=True)
    assert len(vectors) == 1
    assert len(vectors[0]) == EMBEDDING_DIM


@pytest.mark.asyncio
async def test_error_handling_and_secret_redaction(monkeypatch):
    secret_gemini = "AIzaVerySecretKey1234567890"
    secret_openai = "sk-VerySecretKey1234567890"

    assert secret_gemini not in sanitize_error_message(f"Error calling ?key={secret_gemini}")
    assert secret_openai not in sanitize_error_message(f"Header Bearer {secret_openai} failed")

    class _ErrorClient:
        def __init__(self, status_code=None, exc=None):
            self.status_code = status_code
            self.exc = exc

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def post(self, *args, **kwargs):
            if self.exc:
                raise self.exc
            return _MockResponse(self.status_code)

    # 401 -> LLMAuthError without leaking key
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **kw: _ErrorClient(status_code=401))
    with pytest.raises(LLMAuthError) as auth_err:
        await LLMProvider(Settings(llm_provider="openai", openai_api_key=secret_openai)).generate_text(
            [{"role": "user", "content": "hi"}]
        )
    assert secret_openai not in str(auth_err.value)

    # 429 -> LLMRateLimitError
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **kw: _ErrorClient(status_code=429))
    with pytest.raises(LLMRateLimitError):
        await LLMProvider(Settings(llm_provider="gemini", gemini_api_key=secret_gemini)).generate_text(
            [{"role": "user", "content": "hi"}]
        )

    # Timeout -> LLMTimeoutError
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **kw: _ErrorClient(exc=httpx.ReadTimeout("timed out")))
    with pytest.raises(LLMTimeoutError):
        await LLMProvider(Settings(llm_provider="gemini", gemini_api_key=secret_gemini)).generate_text(
            [{"role": "user", "content": "hi"}]
        )

    # Network error -> LLMNetworkError
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **kw: _ErrorClient(exc=httpx.ConnectError("dns failed")))
    with pytest.raises(LLMNetworkError):
        await LLMProvider(Settings(llm_provider="openai", openai_api_key=secret_openai)).generate_text(
            [{"role": "user", "content": "hi"}]
        )
