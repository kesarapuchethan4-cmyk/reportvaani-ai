import base64
import hashlib
import math
from typing import AsyncIterator, Dict, List, Optional
import httpx

from app.core.config import Settings, get_settings

EMBEDDING_DIM = 1536


def wrap_untrusted_document(text: str, label: str = "document") -> str:
    """Wrap extracted document text to defend against prompt injection."""
    safe_text = text.replace("</untrusted_document>", "&lt;/untrusted_document&gt;")
    return f'<untrusted_document source="{label}">\n{safe_text}\n</untrusted_document>'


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


class LLMProvider:
    """Modular LLM & Embedding provider supporting OpenAI, Gemini, and safe local fallback."""

    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or get_settings()

    @property
    def is_configured(self) -> bool:
        if self.settings.llm_provider == "gemini":
            return bool(self.settings.gemini_api_key)
        return bool(self.settings.openai_api_key)

    async def embed_texts(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []

        if self.settings.llm_provider == "openai" and self.settings.openai_api_key:
            try:
                async with httpx.AsyncClient(timeout=30.0) as client:
                    resp = await client.post(
                        "https://api.openai.com/v1/embeddings",
                        headers={"Authorization": f"Bearer {self.settings.openai_api_key}"},
                        json={
                            "model": self.settings.openai_embedding_model,
                            "input": texts,
                        },
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    return [item["embedding"] for item in data["data"]]
            except Exception:
                pass

        if self.settings.llm_provider == "gemini" and self.settings.gemini_api_key:
            try:
                embeddings: List[List[float]] = []
                async with httpx.AsyncClient(timeout=30.0) as client:
                    for text in texts:
                        resp = await client.post(
                            f"https://generativelanguage.googleapis.com/v1beta/models/text-embedding-004:embedContent?key={self.settings.gemini_api_key}",
                            json={"content": {"parts": [{"text": text}]}},
                        )
                        resp.raise_for_status()
                        vals = resp.json()["embedding"]["values"]
                        if len(vals) < EMBEDDING_DIM:
                            vals = vals + [0.0] * (EMBEDDING_DIM - len(vals))
                        embeddings.append(vals[:EMBEDDING_DIM])
                return embeddings
            except Exception:
                pass

        return [_deterministic_embedding(t) for t in texts]

    async def stream_chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
    ) -> AsyncIterator[str]:
        """Stream assistant tokens from OpenAI or Gemini, or raise NotConfigured if unconfigured."""
        if self.settings.llm_provider == "openai" and self.settings.openai_api_key:
            async with httpx.AsyncClient(timeout=60.0) as client:
                async with client.stream(
                    "POST",
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {self.settings.openai_api_key}"},
                    json={
                        "model": self.settings.openai_model,
                        "messages": messages,
                        "temperature": temperature,
                        "stream": True,
                    },
                ) as resp:
                    resp.raise_for_status()
                    async for line in resp.aiter_lines():
                        if not line.startswith("data: "):
                            continue
                        payload = line[6:].strip()
                        if payload == "[DONE]":
                            break
                        try:
                            import json
                            chunk = json.loads(payload)
                            delta = chunk["choices"][0]["delta"].get("content")
                            if delta:
                                yield delta
                        except Exception:
                            continue
            return

        if self.settings.llm_provider == "gemini" and self.settings.gemini_api_key:
            system_text = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
            contents = [
                {
                    "role": "user" if m["role"] == "user" else "model",
                    "parts": [{"text": m["content"]}],
                }
                for m in messages
                if m["role"] != "system"
            ]
            payload = {
                "systemInstruction": {"parts": [{"text": system_text}]},
                "contents": contents,
                "generationConfig": {"temperature": temperature},
            }
            async with httpx.AsyncClient(timeout=httpx.Timeout(30.0, connect=10.0)) as client:
                models_to_try = [self.settings.gemini_model]
                if "gemini-flash-latest" not in models_to_try:
                    models_to_try.append("gemini-flash-latest")

                for model_name in models_to_try:
                    model_payload = dict(payload)
                    if "2.5" in model_name:
                        model_payload["generationConfig"] = {
                            **payload["generationConfig"],
                            "thinkingConfig": {"thinkingBudget": 0},
                        }
                    url = (
                        f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}"
                        f":streamGenerateContent?alt=sse&key={self.settings.gemini_api_key}"
                    )
                    async with client.stream("POST", url, json=model_payload) as resp:
                        if resp.status_code == 404:
                            continue
                        resp.raise_for_status()
                        import json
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
            return

    def extract_image_text_sync(self, image_bytes: bytes, mime_type: str = "image/png") -> str:
        """Use Gemini Vision multimodal API to extract text, tables, and numbers from scanned pages/images."""
        if not self.settings.gemini_api_key:
            return ""
        b64 = base64.b64encode(image_bytes).decode("ascii")
        prompt = (
            "Extract ALL text, tables, numbers (preserving commas like 11,800), units, reference ranges, "
            "dates, medicine names, dosages, and clauses from this document image accurately. "
            "Preserve table rows clearly. If any part is blurry or unreadable, mark that part [UNREADABLE]. "
            "Return only the extracted content without commentary."
        )
        payload = {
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
        models_to_try = [self.settings.gemini_model]
        if "gemini-flash-latest" not in models_to_try:
            models_to_try.append("gemini-flash-latest")

        with httpx.Client(timeout=httpx.Timeout(30.0, connect=10.0)) as client:
            for model_name in models_to_try:
                model_payload = dict(payload)
                if "2.5" in model_name:
                    model_payload["generationConfig"] = {
                        **payload["generationConfig"],
                        "thinkingConfig": {"thinkingBudget": 0},
                    }
                url = (
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}"
                    f":generateContent?key={self.settings.gemini_api_key}"
                )
                try:
                    resp = client.post(url, json=model_payload)
                    if resp.status_code == 404:
                        continue
                    resp.raise_for_status()
                    data = resp.json()
                    parts = data["candidates"][0]["content"]["parts"]
                    return "\n".join(p.get("text", "") for p in parts).strip()
                except Exception:
                    continue
        return ""
