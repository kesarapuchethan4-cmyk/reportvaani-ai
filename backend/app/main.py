from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.auth import router as auth_router
from app.api.v1.chat import router as chat_router
from app.api.v1.conversations import router as conversations_router
from app.api.v1.documents import router as documents_router
from app.api.v1.legal import router as legal_router
from app.api.v1.medical import router as medical_router
from app.api.v1.speech import router as speech_router
from app.api.v1.translate import router as translate_router
from app.api.v1.voice import router as voice_router
from app.core.config import get_settings
from app.core.database import init_db
from app.core.firebase import is_firebase_auth_enabled
from app.core.languages import EXPLANATION_STYLES, SUPPORTED_LANGUAGES
from app.providers.llm import validate_llm_configuration

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    validate_llm_configuration(settings, strict=False)
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="REPORTVAANI — Multilingual Voice-First AI Document & Health Assistant",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_origin_regex=r"https://reportvaani.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


app.include_router(auth_router)
app.include_router(documents_router)
app.include_router(conversations_router)
app.include_router(chat_router)
app.include_router(speech_router)
app.include_router(voice_router)
app.include_router(translate_router)
app.include_router(medical_router)
app.include_router(legal_router)


@app.get("/health", tags=["system"])
async def health_check():
    return {
        "status": "ok",
        "service": "reportvaani-backend",
        "version": "1.0.0",
        "database": "sqlite",
        "auth_mode": "firebase" if is_firebase_auth_enabled() else "local_jwt",
        "llm_provider": settings.llm_provider,
        "llm_configured": bool(validate_llm_configuration(settings, strict=False)["configured"]),
        "speech_provider": settings.speech_provider,
    }


@app.get("/api/v1/languages", tags=["metadata"])
async def list_languages():
    return {
        "languages": [
            {
                "code": lang.code,
                "name_en": lang.name_en,
                "native_name": lang.native_name,
                "speech_locale": lang.speech_locale,
            }
            for lang in SUPPORTED_LANGUAGES.values()
        ],
        "explanation_styles": EXPLANATION_STYLES,
    }
