import uuid
from fastapi.testclient import TestClient

from app.core import auth as core_auth
from app.core.database import get_db, init_db
from app.main import app

client = TestClient(app)


def test_firebase_token_provisions_user_and_blocks_legacy_login(monkeypatch):
    init_db()
    monkeypatch.setattr(core_auth, "is_firebase_auth_enabled", lambda: True)
    from app.api.v1 import auth as api_auth
    monkeypatch.setattr(api_auth, "is_firebase_auth_enabled", lambda: True)

    fb_uid = f"fb-{uuid.uuid4().hex[:12]}"
    fb_email = f"{fb_uid}@example.com"

    def _mock_verify(token: str):
        if token == "valid-fb-token":
            return {
                "uid": fb_uid,
                "email": fb_email,
                "name": "Asha Devi",
                "email_verified": True,
            }
        if token == "expired-fb-token":
            raise ValueError("Token expired")
        raise ValueError("Invalid token")

    monkeypatch.setattr(core_auth, "verify_firebase_id_token", _mock_verify)

    # 1. Valid Firebase token -> provisions user in SQLite and succeeds on /auth/me
    me_res = client.get("/auth/me", headers={"Authorization": "Bearer valid-fb-token"})
    assert me_res.status_code == 200
    assert me_res.json()["user_id"] == fb_uid
    assert me_res.json()["email"] == fb_email

    # 2. Invalid / expired token -> 401
    bad_res = client.get("/auth/me", headers={"Authorization": "Bearer expired-fb-token"})
    assert bad_res.status_code == 401

    # 3. Missing token -> 401
    no_res = client.get("/auth/me")
    assert no_res.status_code == 401

    # 4. Old local login/signup disabled when Firebase Auth is active
    assert client.post("/auth/login", json={"email": fb_email, "password": "secret"}).status_code == 410
    assert client.post("/auth/signup", json={"email": fb_email, "password": "secret"}).status_code == 410


def test_legacy_sqlite_user_migration_preserves_data_and_isolates_users(monkeypatch):
    init_db()
    monkeypatch.setattr(core_auth, "is_firebase_auth_enabled", lambda: True)

    legacy_id = f"legacy-{uuid.uuid4().hex[:10]}"
    legacy_email = f"{legacy_id}@example.com"
    conv_id = f"conv-{uuid.uuid4().hex[:10]}"

    with get_db() as conn:
        conn.execute(
            "INSERT INTO users (id, email, password_hash, full_name, created_at) VALUES (?, ?, 'hash', 'Legacy User', datetime('now'))",
            (legacy_id, legacy_email),
        )
        conn.execute(
            "INSERT INTO conversations (id, user_id, title, language, explanation_style, created_at, updated_at) "
            "VALUES (?, ?, 'Old Medical Chat', 'en', 'simple', datetime('now'), datetime('now'))",
            (conv_id, legacy_id),
        )

    fb_uid_owner = f"fb-owner-{uuid.uuid4().hex[:8]}"
    fb_uid_other = f"fb-other-{uuid.uuid4().hex[:8]}"

    def _mock_verify(token: str):
        if token == "owner-token":
            return {"uid": fb_uid_owner, "email": legacy_email, "email_verified": True}
        if token == "unverified-token":
            return {"uid": fb_uid_other, "email": legacy_email, "email_verified": False}
        if token == "hijack-token":
            return {"uid": fb_uid_other, "email": legacy_email, "email_verified": True}
        if token == "other-user-token":
            return {"uid": fb_uid_other, "email": f"{fb_uid_other}@example.com", "email_verified": True}
        raise ValueError("Invalid token")

    monkeypatch.setattr(core_auth, "verify_firebase_id_token", _mock_verify)

    # Unverified Firebase token cannot claim a legacy account
    unverified_res = client.get("/auth/me", headers={"Authorization": "Bearer unverified-token"})
    assert unverified_res.status_code == 409

    # Verified owner links to legacy_id and can access existing conversation
    owner_me = client.get("/auth/me", headers={"Authorization": "Bearer owner-token"})
    assert owner_me.status_code == 200
    assert owner_me.json()["user_id"] == legacy_id

    convs_res = client.get("/api/v1/conversations", headers={"Authorization": "Bearer owner-token"})
    assert convs_res.status_code == 200
    assert any(c["id"] == conv_id for c in convs_res.json()["conversations"])

    # Different Firebase UID cannot hijack already-linked email
    hijack_res = client.get("/auth/me", headers={"Authorization": "Bearer hijack-token"})
    assert hijack_res.status_code == 409

    # Another user cannot read legacy owner's conversation
    other_conv = client.get(f"/api/v1/conversations/{conv_id}/messages", headers={"Authorization": "Bearer other-user-token"})
    assert other_conv.status_code == 404
