import os
import sys
import jwt
import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

# Ensure backend/ is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.api.v1.auth import LoginRequest, SignupRequest, login, signup  # noqa: E402
from app.core.auth import verify_local_jwt  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.main import app, health_check, list_languages  # noqa: E402


def _run_coro(coro):
    """Drive an async coroutine without creating a socketpair event loop."""
    try:
        while True:
            coro.send(None)
    except StopIteration as exc:
        return exc.value


def test_health_endpoint():
    data = _run_coro(health_check())
    assert data["status"] == "ok"
    assert data["service"] == "reportvaani-backend"
    assert data["database"] == "sqlite"
    assert data["auth_mode"] in ("firebase", "local_jwt")


def test_languages_endpoint():
    data = _run_coro(list_languages())
    codes = {lang["code"] for lang in data["languages"]}
    assert codes == {"te", "hi", "en", "ta", "kn", "ml", "mr", "bn", "gu"}


def test_routes_registered():
    paths = set(app.openapi()["paths"].keys())
    assert "/health" in paths
    assert "/api/v1/languages" in paths
    assert "/auth/signup" in paths
    assert "/auth/login" in paths
    assert "/auth/me" in paths


def test_auth_me_requires_token():
    settings = get_settings()
    with pytest.raises(HTTPException) as exc_info:
        verify_local_jwt(credentials=None, settings=settings)
    assert exc_info.value.status_code == 401


def test_local_signup_login_and_jwt_verification(monkeypatch):
    from app.api.v1 import auth as api_auth
    from app.core import auth as core_auth

    monkeypatch.setattr(api_auth, "is_firebase_auth_enabled", lambda: False)
    monkeypatch.setattr(core_auth, "is_firebase_auth_enabled", lambda: False)
    signup_res = _run_coro(
        signup(SignupRequest(email="patient@example.com", password="password123", full_name="Demo Patient"))
    )
    assert signup_res["access_token"]
    assert signup_res["user"]["email"] == "patient@example.com"

    login_res = _run_coro(login(LoginRequest(email="patient@example.com", password="password123")))
    token = login_res["access_token"]
    settings = get_settings()
    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
    user = verify_local_jwt(credentials=creds, settings=settings)
    assert user.email == "patient@example.com"
    assert user.full_name == "Demo Patient"
