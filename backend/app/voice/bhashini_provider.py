import base64
from typing import Any, Dict, Tuple
import httpx

from app.voice.base import SpeechProvider, split_text_for_tts, strip_markdown_for_tts

ULCA_CONFIG_URL = "https://meity-auth.ulcacontrib.org/ulca/apis/v0/model/getModelsPipeline"
DHRUVA_DEFAULT_CALLBACK = "https://dhruva-api.bhashini.gov.in/services/inference/pipeline"


class BhashiniSpeechProvider(SpeechProvider):
    """Two-step BHASHINI ULCA Config + Dhruva Inference adapter."""

    provider_name = "bhashini"

    def __init__(self, user_id: str, ulca_api_key: str, inference_api_key: str = ""):
        self.user_id = user_id
        self.ulca_api_key = ulca_api_key
        self.inference_api_key = inference_api_key
        self._pipeline_cache: Dict[Tuple[str, str], Dict[str, str]] = {}

    async def _get_pipeline_config(self, language_code: str, task_type: str) -> Dict[str, str]:
        cache_key = (language_code, task_type)
        if cache_key in self._pipeline_cache:
            return self._pipeline_cache[cache_key]

        payload = {
            "pipelineTasks": [
                {
                    "taskType": task_type,
                    "config": {"language": {"sourceLanguage": language_code}},
                }
            ],
            "pipelineRequestConfig": {"pipelineId": "64392f96daac500b55c543cd"},
        }
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                ULCA_CONFIG_URL,
                headers={"ulcaApiKey": self.ulca_api_key, "userID": self.user_id},
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()

        endpoint = data.get("pipelineInferenceAPIEndPoint", {})
        callback_url = endpoint.get("callbackUrl") or DHRUVA_DEFAULT_CALLBACK
        inf_key_obj = endpoint.get("inferenceApiKey", {})
        inf_key = inf_key_obj.get("value") or self.inference_api_key

        service_id = ""
        resp_configs = data.get("pipelineResponseConfig") or []
        if resp_configs:
            configs = resp_configs[0].get("config") or []
            if configs:
                service_id = configs[0].get("serviceId", "")

        cfg = {
            "callback_url": callback_url,
            "inference_api_key": inf_key,
            "service_id": service_id,
        }
        self._pipeline_cache[cache_key] = cfg
        return cfg

    async def transcribe(
        self,
        audio_bytes: bytes,
        mime_type: str,
        language_code: str,
    ) -> Dict[str, Any]:
        cfg = await self._get_pipeline_config(language_code, "asr")
        b64_audio = base64.b64encode(audio_bytes).decode("ascii")
        payload = {
            "pipelineTasks": [
                {
                    "taskType": "asr",
                    "config": {
                        "language": {"sourceLanguage": language_code},
                        "serviceId": cfg["service_id"],
                    },
                }
            ],
            "inputData": {"audio": [{"audioContent": b64_audio}]},
        }
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                cfg["callback_url"],
                headers={"Authorization": cfg["inference_api_key"]},
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()

        transcript = data["pipelineResponse"][0]["output"][0].get("source", "")
        return {
            "transcript": transcript,
            "confidence": 0.9,
            "provider": self.provider_name,
        }

    async def synthesize(
        self,
        text: str,
        language_code: str,
        voice_gender: str = "female",
        speed: float = 1.0,
    ) -> Dict[str, Any]:
        cfg = await self._get_pipeline_config(language_code, "tts")
        cleaned = strip_markdown_for_tts(text)
        chunks = split_text_for_tts(cleaned, max_chars=2400)

        audios = []
        async with httpx.AsyncClient(timeout=30.0) as client:
            for chunk in chunks:
                payload = {
                    "pipelineTasks": [
                        {
                            "taskType": "tts",
                            "config": {
                                "language": {"sourceLanguage": language_code},
                                "serviceId": cfg["service_id"],
                                "gender": voice_gender.lower(),
                            },
                        }
                    ],
                    "inputData": {"input": [{"source": chunk}]},
                }
                resp = await client.post(
                    cfg["callback_url"],
                    headers={"Authorization": cfg["inference_api_key"]},
                    json=payload,
                )
                resp.raise_for_status()
                data = resp.json()
                audio_content = data["pipelineResponse"][0]["audio"][0].get("audioContent", "")
                if audio_content:
                    audios.append(audio_content)

        return {
            "audio_base64": audios[0] if audios else "",
            "audio_chunks": audios,
            "mime_type": "audio/wav",
            "provider": self.provider_name,
            "cleaned_text": cleaned,
        }
