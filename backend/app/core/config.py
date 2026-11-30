from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_DIR = Path(__file__).resolve().parents[2]
_BACKEND_ENV = str(_BACKEND_DIR / ".env")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", _BACKEND_ENV),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "REPORTVAANI API"
    app_env: str = "development"
    backend_cors_origins: str = (
        "http://localhost:3000,"
        "https://reportvaani-ai.vercel.app,"
        "https://reportvaani-qawad1aei-zerogravity4.vercel.app"
    )
    allowed_origins: str = ""
    max_upload_size_mb: int = 20

    # Local Auth & Storage
    jwt_secret: str = "local-dev-secret-key"
    sqlite_db_path: str = str(_BACKEND_DIR / "reportvaani.db")
    uploads_dir: str = str(_BACKEND_DIR / "uploads")

    # Firebase (Production Auth, Firestore & Storage)
    firebase_project_id: str = ""
    firebase_storage_bucket: str = ""
    firebase_credentials_json: str = ""
    use_firebase_auth: bool = False
    use_firestore: bool = False
    use_firebase_storage: bool = False

    # LLM
    llm_provider: str = "gemini"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    @field_validator("llm_provider")
    @classmethod
    def normalize_llm_provider(cls, v: str) -> str:
        return (v or "gemini").strip().lower()

    # Speech
    speech_provider: str = "edge"
    bhashini_user_id: str = ""
    bhashini_api_key: str = ""
    bhashini_ulca_api_key: str = ""
    bhashini_inference_api_key: str = ""
    sarvam_api_key: str = ""

    @property
    def cors_origins_list(self) -> List[str]:
        origins = [
            "http://localhost:3000",
            "https://reportvaani-ai.vercel.app",
        ]
        for raw in (self.backend_cors_origins, self.allowed_origins):
            for o in raw.split(","):
                clean = o.strip().rstrip("/")
                if clean and clean not in origins:
                    origins.append(clean)
        return origins

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
