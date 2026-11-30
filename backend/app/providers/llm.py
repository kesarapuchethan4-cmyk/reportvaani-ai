"""Modular AI provider architecture supporting Google Gemini and OpenAI."""

from __future__ import annotations

from abc import ABC, abstractmethod
import base64
import hashlib
import json
import logging
import math
import re
from typing import AsyncIterator, Dict, List, Optional
import httpx

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

EMBEDDING_DIM = 1536
SUPPORTED_LLM_PROVIDERS = ("gemini", "openai")

_SECRET_PATTERNS = (
    re.compile(r"([?&]key=)[^&\s]+", re.IGNORECASE),
    re.compile(r"(Bearer\s+)[A-Za-z0-9._\-]+", re.IGNORECASE),
    re.compile(r"\bsk-[A-Za-z0-9_\-]{10,}\b"),
    re.compile(r"\bAIza[A-Za-z0-9_\-]{10,}\b"),
)


class LLMProviderError(Exception):
    """Base exception for LLM provider failures."""


class LLMConfigurationError(LLMProviderError):
    """Raised when provider configuration or API key is missing/invalid."""


class LLMAuthError(LLMProviderError):
    """Raised when the provider rejects the API key (401/403)."""


class LLMRateLimitError(LLMProviderError):
    """Raised when the provider rate limit is exceeded (429)."""


class LLMTimeoutError(LLMProviderError):
    """Raised when an LLM API request times out."""


class LLMNetworkError(LLMProviderError):
    """Raised on network or transport failure communicating with the provider."""


def sanitize_error_message(message: str) -> str:
    """Redact any accidental API keys or bearer tokens from error strings."""
    cleaned = str(message or "")
    for pattern in _SECRET_PATTERNS:
        if pattern.groups:
            cleaned = pattern.sub(r"\1[REDACTED]", cleaned)
        else:
            cleaned = pattern.sub("[REDACTED]", cleaned)
    return cleaned


def wrap_untrusted_document(text: str, label: str = "document") -> str:
    """Wrap extracted document text to defend against prompt injection."""
    safe_text = text.replace("</untrusted_document>", "&lt;/untrusted_document&gt;")
    return f'<untrusted_document source="{label}">\n{safe_text}\n</untrusted_document>'


def _normalize_embedding_dim(vals: List[float], dim: int = EMBEDDING_DIM) -> List[float]:
    if len(vals) < dim:
        return vals + [0.0] * (dim - len(vals))
    return vals[:dim]


def _deterministic_embedding(text: str, dim: int = EMBEDDING_DIM) -> List[float]:
    """Deterministic unit-normalized fallback embedding when no API key is configured."""
    vec = [0.0] * dim
    tokens = text.lower().split()
    if not tokens:
        return vec
    for tok in tokens:
        digest = hashlib.sha256(tok.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:4], "big") % dim
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def _merge_system_instruction(
    messages: List[Dict[str, str]],
    system_instruction: Optional[str] = None,
) -> List[Dict[str, str]]:
    if not system_instruction:
        return messages
    return [{"role": "system", "content": system_instruction}, *messages]


def _raise_for_http_status(provider: str, status_code: int) -> None:
    if status_code in (401, 403):
        raise LLMAuthError(f"{provider} authentication failed (HTTP {status_code}). Check your API key.")
    if status_code == 429:
        raise LLMRateLimitError(f"{provider} rate limit exceeded (HTTP 429). Please retry shortly.")
    if status_code >= 500:
        raise LLMProviderError(f"{provider} service error (HTTP {status_code}).")
    if status_code >= 400:
        raise LLMProviderError(f"{provider} request rejected (HTTP {status_code}).")


class BaseLLMProvider(ABC):
    """Common interface for all ReportVani LLM providers."""

    provider_name: str = "base"

    def __init__(self, settings: Settings):
        self.settings = settings

    @property
    @abstractmethod
    def is_configured(self) -> bool:
        """Return True when the provider has a non-empty API key configured."""

    @abstractmethod
    async def generate_text(
        self,
        messages: List[Dict[str, str]],
        system_instruction: Optional[str] = None,
        temperature: float = 0.3,
    ) -> str:
        """Generate a complete text response from conversation messages."""

    @abstractmethod
    async def stream_chat(
        self,
        messages: List[Dict[str, str]],
        system_instruction: Optional[str] = None,
        temperature: float = 0.3,
    ) -> AsyncIterator[str]:
        """Stream response tokens from conversation messages."""

    @abstractmethod
    async def embed_texts(
        self,
        texts: List[str],
        raise_on_error: bool = False,
    ) -> List[List[float]]:
        """Generate embeddings compatible with EMBEDDING_DIM."""

    @abstractmethod
    def extract_image_text_sync(self, image_bytes: bytes, mime_type: str = "image/png") -> str:
        """Extract text/tables from an image synchronously using multimodal vision."""


class OpenAIProvider(BaseLLMProvider):
    """OpenAI Chat Completions, Embeddings, and Vision provider."""

    provider_name = "openai"

    @property
    def is_configured(self) -> bool:
        return bool((self.settings.openai_api_key or "").strip())

    def _headers(self) -> Dict[str, str]:
        if not self.is_configured:
            raise LLMConfigurationError("OPENAI_API_KEY is not configured.")
        return {
            "Authorization": f"Bearer {self.settings.openai_api_key.strip()}",
            "Content-Type": "application/json",
        }

    async def generate_text(
        self,
        messages: List[Dict[str, str]],
        system_instruction: Optional[str] = None,
        temperature: float = 0.3,
    ) -> str:
        headers = self._headers()
        merged = _merge_system_instruction(messages, system_instruction)
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(45.0, connect=10.0)) as client:
                resp = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers=headers,
                    json={
                        "model": self.settings.openai_model,
                        "messages": merged,
                        "temperature": temperature,
                    },
                )
                if resp.status_code >= 400:
                    _raise_for_http_status("OpenAI", resp.status_code)
                data = resp.json()
                return (data["choices"][0]["message"].get("content") or "").strip()
        except LLMProviderError:
            raise
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError(f"OpenAI request timed out: {sanitize_error_message(str(exc))}") from exc
        except httpx.RequestError as exc:
            raise LLMNetworkError(f"OpenAI network error: {sanitize_error_message(str(exc))}") from exc

    async def stream_chat(
        self,
        messages: List[Dict[str, str]],
        system_instruction: Optional[str] = None,
        temperature: float = 0.3,
    ) -> AsyncIterator[str]:
        headers = self._headers()
        merged = _merge_system_instruction(messages, system_instruction)
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(60.0, connect=10.0)) as client:
                async with client.stream(
                    "POST",
                    "https://api.openai.com/v1/chat/completions",
                    headers=headers,
                    json={
                        "model": self.settings.openai_model,
                        "messages": merged,
                        "temperature": temperature,
                        "stream": True,
                    },
                ) as resp:
                    if resp.status_code >= 400:
                        _raise_for_http_status("OpenAI", resp.status_code)
                    async for line in resp.aiter_lines():
                        if not line.startswith("data: "):
                            continue
                        payload = line[6:].strip()
                        if payload == "[DONE]":
                            break
                        try:
                            chunk = json.loads(payload)
                            delta = chunk["choices"][0]["delta"].get("content")
                            if delta:
                                yield delta
                        except Exception:
                            continue
        except LLMProviderError:
            raise
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError(f"OpenAI stream timed out: {sanitize_error_message(str(exc))}") from exc
        except httpx.RequestError as exc:
            raise LLMNetworkError(f"OpenAI network error: {sanitize_error_message(str(exc))}") from exc

    async def embed_texts(
        self,
        texts: List[str],
        raise_on_error: bool = False,
    ) -> List[List[float]]:
        if not texts:
            return []
        if not self.is_configured:
            if raise_on_error:
                raise LLMConfigurationError("OPENAI_API_KEY is not configured.")
            return [_deterministic_embedding(t) for t in texts]

        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(30.0, connect=10.0)) as client:
                resp = await client.post(
                    "https://api.openai.com/v1/embeddings",
                    headers=self._headers(),
                    json={
                        "model": self.settings.openai_embedding_model,
                        "input": texts,
                    },
                )
                if resp.status_code >= 400:
                    _raise_for_http_status("OpenAI Embeddings", resp.status_code)
                data = resp.json()
                return [_normalize_embedding_dim(item["embedding"]) for item in data["data"]]
        except LLMProviderError as exc:
            if raise_on_error:
                raise
            logger.warning("Falling back to deterministic embeddings: %s", sanitize_error_message(str(exc)))
        except httpx.TimeoutException as exc:
            if raise_on_error:
                raise LLMTimeoutError(f"OpenAI embeddings timed out: {sanitize_error_message(str(exc))}") from exc
            logger.warning("OpenAI embeddings timed out; using deterministic fallback.")
        except httpx.RequestError as exc:
            if raise_on_error:
                raise LLMNetworkError(f"OpenAI embeddings network error: {sanitize_error_message(str(exc))}") from exc
            logger.warning("OpenAI embeddings network error; using deterministic fallback.")
        return [_deterministic_embedding(t) for t in texts]

    def extract_image_text_sync(self, image_bytes: bytes, mime_type: str = "image/png") -> str:
        if not self.is_configured:
            return ""
        b64 = base64.b64encode(image_bytes).decode("ascii")
        prompt = (
            "Extract ALL text, tables, numbers (preserving commas like 11,800), units, reference ranges, "
            "dates, medicine names, dosages, and clauses from this document image accurately. "
            "Preserve table rows clearly. If any part is blurry or unreadable, mark that part [UNREADABLE]. "
            "Return only the extracted content without commentary."
        )
        try:
            with httpx.Client(timeout=httpx.Timeout(30.0, connect=10.0)) as client:
                resp = client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers=self._headers(),
                    json={
                        "model": self.settings.openai_model,
                        "temperature": 0.0,
                        "messages": [
                            {
                                "role": "user",
                                "content": [
                                    {"type": "text", "text": prompt},
                                    {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{b64}"}},
                                ],
                            }
                        ],
                    },
                )
                if resp.status_code >= 400:
                    _raise_for_http_status("OpenAI Vision", resp.status_code)
                data = resp.json()
                return (data["choices"][0]["message"].get("content") or "").strip()
        except Exception as exc:
            logger.warning("OpenAI vision extraction failed: %s", sanitize_error_message(str(exc)))
            return ""


class GeminiProvider(BaseLLMProvider):
    """Google Gemini generateContent, streamGenerateContent, Embeddings, and Vision provider."""

    provider_name = "gemini"

    @property
    def is_configured(self) -> bool:
        return bool((self.settings.gemini_api_key or "").strip())

    def _headers(self) -> Dict[str, str]:
        if not self.is_configured:
            raise LLMConfigurationError("GEMINI_API_KEY is not configured.")
        return {
            "x-goog-api-key": self.settings.gemini_api_key.strip(),
            "Content-Type": "application/json",
        }

    def _build_payload(
        self,
        messages: List[Dict[str, str]],
        system_instruction: Optional[str] = None,
        temperature: float = 0.3,
    ) -> Dict[str, object]:
        merged = _merge_system_instruction(messages, system_instruction)
        system_text = "\n\n".join(m["content"] for m in merged if m["role"] == "system")
        contents = [
            {
                "role": "user" if m["role"] == "user" else "model",
                "parts": [{"text": m["content"]}],
            }
            for m in merged
            if m["role"] != "system"
        ]
        payload: Dict[str, object] = {
            "contents": contents,
            "generationConfig": {"temperature": temperature},
        }
        if system_text:
            payload["systemInstruction"] = {"parts": [{"text": system_text}]}
        return payload

    def _models_to_try(self) -> List[str]:
        models = [self.settings.gemini_model]
        if "gemini-flash-latest" not in models:
            models.append("gemini-flash-latest")
        return models

    async def generate_text(
        self,
        messages: List[Dict[str, str]],
        system_instruction: Optional[str] = None,
        temperature: float = 0.3,
    ) -> str:
        headers = self._headers()
        base_payload = self._build_payload(messages, system_instruction, temperature)
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(45.0, connect=10.0)) as client:
                for model_name in self._models_to_try():
                    model_payload = dict(base_payload)
                    if "2.5" in model_name:
                        model_payload["generationConfig"] = {
                            **dict(base_payload["generationConfig"]),  # type: ignore[arg-type]
                            "thinkingConfig": {"thinkingBudget": 0},
                        }
                    url = (
                        f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}"
                        f":generateContent"
                    )
                    resp = await client.post(url, headers=headers, json=model_payload)
                    if resp.status_code == 404:
                        continue
                    if resp.status_code >= 400:
                        _raise_for_http_status("Gemini", resp.status_code)
                    data = resp.json()
                    parts = data["candidates"][0]["content"]["parts"]
                    return "\n".join(p.get("text", "") for p in parts).strip()
                raise LLMProviderError(f"Gemini model '{self.settings.gemini_model}' was not found (HTTP 404).")
        except LLMProviderError:
            raise
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError(f"Gemini request timed out: {sanitize_error_message(str(exc))}") from exc
        except httpx.RequestError as exc:
            raise LLMNetworkError(f"Gemini network error: {sanitize_error_message(str(exc))}") from exc

    async def stream_chat(
        self,
        messages: List[Dict[str, str]],
        system_instruction: Optional[str] = None,
        temperature: float = 0.3,
    ) -> AsyncIterator[str]:
        headers = self._headers()
        base_payload = self._build_payload(messages, system_instruction, temperature)
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(30.0, connect=10.0)) as client:
                for model_name in self._models_to_try():
                    model_payload = dict(base_payload)
                    if "2.5" in model_name:
                        model_payload["generationConfig"] = {
                            **dict(base_payload["generationConfig"]),  # type: ignore[arg-type]
                            "thinkingConfig": {"thinkingBudget": 0},
                        }
                    url = (
                        f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}"
                        f":streamGenerateContent?alt=sse"
                    )
                    async with client.stream("POST", url, headers=headers, json=model_payload) as resp:
                        if resp.status_code == 404:
                            continue
                        if resp.status_code >= 400:
                            _raise_for_http_status("Gemini", resp.status_code)
                        async for line in resp.aiter_lines():
                            if not line.startswith("data: "):
                                continue
                            raw = line[6:].strip()
                            if not raw:
                                continue
                            try:
                                chunk = json.loads(raw)
                                parts = chunk["candidates"][0]["content"]["parts"]
                                for p in parts:
                                    t = p.get("text")
                                    if t:
                                        yield t
                            except Exception:
                                continue
                        return
                raise LLMProviderError(f"Gemini model '{self.settings.gemini_model}' was not found (HTTP 404).")
        except LLMProviderError:
            raise
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError(f"Gemini stream timed out: {sanitize_error_message(str(exc))}") from exc
        except httpx.RequestError as exc:
            raise LLMNetworkError(f"Gemini network error: {sanitize_error_message(str(exc))}") from exc

    async def embed_texts(
        self,
        texts: List[str],
        raise_on_error: bool = False,
    ) -> List[List[float]]:
        if not texts:
            return []
        if not self.is_configured:
            if raise_on_error:
                raise LLMConfigurationError("GEMINI_API_KEY is not configured.")
            return [_deterministic_embedding(t) for t in texts]

        try:
            embeddings: List[List[float]] = []
            async with httpx.AsyncClient(timeout=httpx.Timeout(30.0, connect=10.0)) as client:
                for text in texts:
                    resp = await client.post(
                        "https://generativelanguage.googleapis.com/v1beta/models/text-embedding-004:embedContent",
                        headers=self._headers(),
                        json={"content": {"parts": [{"text": text}]}},
                    )
                    if resp.status_code >= 400:
                        _raise_for_http_status("Gemini Embeddings", resp.status_code)
                    vals = resp.json()["embedding"]["values"]
                    embeddings.append(_normalize_embedding_dim(vals))
            return embeddings
        except LLMProviderError as exc:
            if raise_on_error:
                raise
            logger.warning("Falling back to deterministic embeddings: %s", sanitize_error_message(str(exc)))
        except httpx.TimeoutException as exc:
            if raise_on_error:
                raise LLMTimeoutError(f"Gemini embeddings timed out: {sanitize_error_message(str(exc))}") from exc
            logger.warning("Gemini embeddings timed out; using deterministic fallback.")
        except httpx.RequestError as exc:
            if raise_on_error:
                raise LLMNetworkError(f"Gemini embeddings network error: {sanitize_error_message(str(exc))}") from exc
            logger.warning("Gemini embeddings network error; using deterministic fallback.")
        return [_deterministic_embedding(t) for t in texts]

    def extract_image_text_sync(self, image_bytes: bytes, mime_type: str = "image/png") -> str:
        if not self.is_configured:
            return ""
        b64 = base64.b64encode(image_bytes).decode("ascii")
        prompt = (
            "Extract ALL text, tables, numbers (preserving commas like 11,800), units, reference ranges, "
            "dates, medicine names, dosages, and clauses from this document image accurately. "
            "Preserve table rows clearly. If any part is blurry or unreadable, mark that part [UNREADABLE]. "
            "Return only the extracted content without commentary."
        )
        base_payload: Dict[str, object] = {
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {"text": prompt},
                        {"inlineData": {"mimeType": mime_type, "data": b64}},
                    ],
                }
            ],
            "generationConfig": {"temperature": 0.0},
        }
        try:
            with httpx.Client(timeout=httpx.Timeout(30.0, connect=10.0)) as client:
                for model_name in self._models_to_try():
                    model_payload = dict(base_payload)
                    if "2.5" in model_name:
                        model_payload["generationConfig"] = {
                            **dict(base_payload["generationConfig"]),  # type: ignore[arg-type]
                            "thinkingConfig": {"thinkingBudget": 0},
                        }
                    url = (
                        f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}"
                        f":generateContent"
                    )
                    resp = client.post(url, headers=self._headers(), json=model_payload)
                    if resp.status_code == 404:
                        continue
                    if resp.status_code >= 400:
                        _raise_for_http_status("Gemini Vision", resp.status_code)
                    data = resp.json()
                    parts = data["candidates"][0]["content"]["parts"]
                    return "\n".join(p.get("text", "") for p in parts).strip()
        except Exception as exc:
            logger.warning("Gemini vision extraction failed: %s", sanitize_error_message(str(exc)))
        return ""


class LLMProvider:
    """Facade selecting GeminiProvider or OpenAIProvider based on LLM_PROVIDER."""

    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or get_settings()
        self._provider = self._build_provider(self.settings)

    @staticmethod
    def _build_provider(settings: Settings) -> BaseLLMProvider:
        provider_name = (settings.llm_provider or "gemini").strip().lower()
        if provider_name == "openai":
            return OpenAIProvider(settings)
        if provider_name == "gemini":
            return GeminiProvider(settings)
        raise LLMConfigurationError(
            f"Unsupported LLM_PROVIDER '{settings.llm_provider}'. Must be 'gemini' or 'openai'."
        )

    @property
    def active_provider(self) -> BaseLLMProvider:
        return self._provider

    @property
    def provider_name(self) -> str:
        return self._provider.provider_name

    @property
    def is_configured(self) -> bool:
        return self._provider.is_configured

    async def generate_text(
        self,
        messages: List[Dict[str, str]],
        system_instruction: Optional[str] = None,
        temperature: float = 0.3,
    ) -> str:
        return await self._provider.generate_text(
            messages=messages,
            system_instruction=system_instruction,
            temperature=temperature,
        )

    async def stream_chat(
        self,
        messages: List[Dict[str, str]],
        system_instruction: Optional[str] = None,
        temperature: float = 0.3,
    ) -> AsyncIterator[str]:
        async for token in self._provider.stream_chat(
            messages=messages,
            system_instruction=system_instruction,
            temperature=temperature,
        ):
            yield token

    async def embed_texts(
        self,
        texts: List[str],
        raise_on_error: bool = False,
    ) -> List[List[float]]:
        if not texts:
            return []
        if (
            self.settings.llm_provider == "gemini"
            and not self._provider.is_configured
            and (self.settings.openai_api_key or "").strip()
        ):
            return await OpenAIProvider(self.settings).embed_texts(texts, raise_on_error=raise_on_error)
        return await self._provider.embed_texts(texts, raise_on_error=raise_on_error)

    def extract_image_text_sync(self, image_bytes: bytes, mime_type: str = "image/png") -> str:
        return self._provider.extract_image_text_sync(image_bytes, mime_type=mime_type)


def validate_llm_configuration(
    settings: Optional[Settings] = None,
    strict: bool = False,
) -> Dict[str, object]:
    """Validate LLM_PROVIDER and active API key during startup without leaking secrets."""
    cfg = settings or get_settings()
    provider_name = (cfg.llm_provider or "").strip().lower()
    warnings: List[str] = []

    if provider_name not in SUPPORTED_LLM_PROVIDERS:
        msg = f"Invalid LLM_PROVIDER '{cfg.llm_provider}'. Expected one of: {', '.join(SUPPORTED_LLM_PROVIDERS)}."
        if strict:
            raise LLMConfigurationError(msg)
        warnings.append(msg)
        return {
            "provider": provider_name,
            "configured": False,
            "model": "",
            "warnings": warnings,
        }

    provider = LLMProvider(cfg)
    model = cfg.gemini_model if provider_name == "gemini" else cfg.openai_model
    if not provider.is_configured:
        key_name = "GEMINI_API_KEY" if provider_name == "gemini" else "OPENAI_API_KEY"
        msg = f"LLM_PROVIDER={provider_name} is selected, but {key_name} is missing."
        if strict:
            raise LLMConfigurationError(msg)
        warnings.append(msg)
        logger.warning(msg)

    return {
        "provider": provider_name,
        "configured": provider.is_configured,
        "model": model,
        "warnings": warnings,
    }
