from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import os
from typing import Optional
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from app.core.config import Settings, get_settings
from app.core.database import get_db, resolve_or_provision_firebase_user
from app.core.firebase import is_firebase_auth_enabled, verify_firebase_id_token

security = HTTPBearer(auto_error=False)


class AuthenticatedUser(BaseModel):
    user_id: str
    email: Optional[str] = None
    full_name: Optional[str] = None
    role: str = "authenticated"


def hash_password(password: str) -> str:
    salt = os.urandom(16).hex()
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), 100_000).hex()
    return f"pbkdf2_sha256${salt}${dk}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        _, salt, expected_dk = stored_hash.split("$", 2)
        actual_dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), 100_000).hex()
        return hmac.compare_digest(actual_dk, expected_dk)
    except Exception:
        return False


def create_access_token(
    user_id: str,
    email: str,
    full_name: str = "",
    settings: Optional[Settings] = None,
    expires_days: int = 7,
) -> str:
    cfg = settings or get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "email": email,
        "full_name": full_name,
        "aud": "authenticated",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=expires_days)).timestamp()),
    }
    return jwt.encode(payload, cfg.jwt_secret, algorithm="HS256")


def verify_local_jwt(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedUser:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    if is_firebase_auth_enabled():
        try:
            claims = verify_firebase_id_token(token)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Invalid Firebase authentication token: {exc}",
                headers={"WWW-Authenticate": "Bearer"},
            )
        uid = claims.get("uid") or claims.get("sub")
        if not uid:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Firebase token missing uid claim.",
            )
        try:
            with get_db() as conn:
                app_user_id = resolve_or_provision_firebase_user(
                    conn,
                    firebase_uid=str(uid),
                    email=claims.get("email"),
                    full_name=claims.get("name") or claims.get("full_name"),
                    email_verified=bool(claims.get("email_verified", False)),
                )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=str(exc),
            )
        return AuthenticatedUser(
            user_id=app_user_id,
            email=claims.get("email"),
            full_name=claims.get("name") or claims.get("full_name"),
            role="authenticated",
        )

    secret = settings.jwt_secret
    if not secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is not configured (missing JWT_SECRET).",
        )

    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            audience="authenticated",
            options={"verify_aud": True},
        )
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has expired.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid authentication token: {exc}",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing subject claim.",
        )

    return AuthenticatedUser(
        user_id=str(user_id),
        email=payload.get("email"),
        full_name=payload.get("full_name"),
        role="authenticated",
    )


# Keep alias for backwards compatibility in tests/imports
verify_supabase_jwt = verify_local_jwt
