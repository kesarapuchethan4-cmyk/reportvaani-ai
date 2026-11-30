"""Firebase Admin SDK initialization and helpers for Auth, Firestore, and Storage."""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, Optional

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_firebase_app = None


def _get_firebase_modules():
    import firebase_admin
    from firebase_admin import auth, credentials, firestore, storage

    return firebase_admin, auth, credentials, firestore, storage


def get_firebase_app():
    """Initialize and return the singleton Firebase Admin app when configured."""
    global _firebase_app
    if _firebase_app is not None:
        return _firebase_app

    settings = get_settings()
    firebase_admin, _, credentials, _, _ = _get_firebase_modules()

    if firebase_admin._apps:
        _firebase_app = firebase_admin.get_app()
        return _firebase_app

    options: Dict[str, Any] = {}
    if settings.firebase_project_id:
        options["projectId"] = settings.firebase_project_id
    if settings.firebase_storage_bucket:
        options["storageBucket"] = settings.firebase_storage_bucket

    cred = None
    if settings.firebase_credentials_json:
        raw = settings.firebase_credentials_json.strip()
        if raw.startswith("{"):
            cred = credentials.Certificate(json.loads(raw))
        else:
            cred = credentials.Certificate(raw)

    _firebase_app = firebase_admin.initialize_app(cred, options or None)
    return _firebase_app


def is_firebase_auth_enabled() -> bool:
    settings = get_settings()
    return bool(settings.use_firebase_auth and settings.firebase_project_id)


def is_firestore_enabled() -> bool:
    settings = get_settings()
    return bool(settings.use_firestore and settings.firebase_project_id)


def is_firebase_storage_enabled() -> bool:
    settings = get_settings()
    return bool(settings.use_firebase_storage and settings.firebase_storage_bucket)


def verify_firebase_id_token(token: str) -> Dict[str, Any]:
    """Verify a Firebase ID token and return its decoded claims."""
    app = get_firebase_app()
    _, auth, _, _, _ = _get_firebase_modules()
    return auth.verify_id_token(token, app=app)


def get_firestore_client():
    """Return a Firestore client bound to the configured Firebase app."""
    app = get_firebase_app()
    _, _, _, firestore, _ = _get_firebase_modules()
    return firestore.client(app=app)


def get_storage_bucket():
    """Return the configured Firebase Storage bucket."""
    settings = get_settings()
    app = get_firebase_app()
    _, _, _, _, storage = _get_firebase_modules()
    bucket_name = settings.firebase_storage_bucket or None
    return storage.bucket(name=bucket_name, app=app)


def upload_blob(storage_path: str, data: bytes, content_type: str = "application/octet-stream") -> None:
    bucket = get_storage_bucket()
    blob = bucket.blob(storage_path)
    blob.upload_from_string(data, content_type=content_type)


def download_blob(storage_path: str) -> bytes:
    bucket = get_storage_bucket()
    blob = bucket.blob(storage_path)
    return blob.download_as_bytes()


def delete_blob(storage_path: str) -> None:
    try:
        bucket = get_storage_bucket()
        blob = bucket.blob(storage_path)
        if blob.exists():
            blob.delete()
    except Exception as exc:
        logger.warning("Failed to delete Firebase Storage blob %s: %s", storage_path, exc)
