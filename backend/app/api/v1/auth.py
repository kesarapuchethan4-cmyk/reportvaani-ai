from datetime import datetime, timezone
import re
import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, field_validator

from app.core.auth import (
    AuthenticatedUser,
    create_access_token,
    hash_password,
    verify_local_jwt,
    verify_password,
)
from app.core.database import get_db
from app.core.firebase import is_firebase_auth_enabled

router = APIRouter(tags=["auth"])
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class SignupRequest(BaseModel):
    email: str
    password: str
    full_name: str = ""

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        clean = v.strip().lower()
        if not _EMAIL_RE.match(clean):
            raise ValueError("Invalid email address.")
        return clean


class LoginRequest(BaseModel):
    email: str
    password: str


def _signup_handler(body: SignupRequest):
    if len(body.password) < 6:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must be at least 6 characters.",
        )

    email = body.email.strip().lower()
    now_iso = datetime.now(timezone.utc).isoformat()
    user_id = str(uuid.uuid4())
    pw_hash = hash_password(body.password)

    with get_db() as conn:
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            )
        conn.execute(
            """
            INSERT INTO users (id, email, password_hash, full_name, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, email, pw_hash, body.full_name.strip(), now_iso),
        )

    token = create_access_token(user_id=user_id, email=email, full_name=body.full_name.strip())
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user_id,
            "email": email,
            "full_name": body.full_name.strip(),
        },
    }


def _login_handler(body: LoginRequest):
    email = body.email.strip().lower()
    with get_db() as conn:
        row = conn.execute(
            "SELECT id, email, password_hash, full_name FROM users WHERE email = ?",
            (email,),
        ).fetchone()

    if not row or not verify_password(body.password, row["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    token = create_access_token(
        user_id=row["id"],
        email=row["email"],
        full_name=row["full_name"] or "",
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": row["id"],
            "email": row["email"],
            "full_name": row["full_name"] or "",
        },
    }


@router.post("/auth/signup")
@router.post("/api/v1/auth/signup")
async def signup(body: SignupRequest):
    if is_firebase_auth_enabled():
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="Local signup is disabled. Please sign up using Firebase Authentication.",
        )
    return _signup_handler(body)


@router.post("/auth/login")
@router.post("/api/v1/auth/login")
async def login(body: LoginRequest):
    if is_firebase_auth_enabled():
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="Local login is disabled. Please sign in using Firebase Authentication.",
        )
    return _login_handler(body)


@router.get("/auth/me")
@router.get("/api/v1/auth/me")
async def get_me(user: AuthenticatedUser = Depends(verify_local_jwt)):
    return {
        "user_id": user.user_id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
    }
