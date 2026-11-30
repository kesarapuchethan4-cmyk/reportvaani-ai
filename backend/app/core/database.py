import os
import sqlite3
from contextlib import contextmanager
from typing import Iterator

from app.core.config import get_settings


def get_db_path() -> str:
    return get_settings().sqlite_db_path


def get_uploads_dir() -> str:
    uploads = get_settings().uploads_dir
    os.makedirs(uploads, exist_ok=True)
    return uploads


def init_db() -> None:
    """Create SQLite database file and all application tables if they do not exist."""
    db_path = get_db_path()
    os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
    get_uploads_dir()

    conn = sqlite3.connect(db_path)
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                full_name TEXT NOT NULL DEFAULT '',
                preferred_language TEXT NOT NULL DEFAULT 'en',
                explanation_style TEXT NOT NULL DEFAULT 'simple',
                auto_speak INTEGER NOT NULL DEFAULT 0,
                speech_rate REAL NOT NULL DEFAULT 1.0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                title TEXT NOT NULL DEFAULT '',
                filename TEXT NOT NULL,
                file_type TEXT NOT NULL,
                file_size INTEGER NOT NULL,
                storage_path TEXT NOT NULL,
                document_type TEXT NOT NULL DEFAULT 'general',
                document_category TEXT NOT NULL DEFAULT 'general',
                page_count INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'pending',
                error_message TEXT,
                report_date TEXT,
                summary TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_documents_user ON documents(user_id, created_at DESC);

            CREATE TABLE IF NOT EXISTS document_pages (
                id TEXT PRIMARY KEY,
                document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                page_number INTEGER NOT NULL,
                extracted_text TEXT NOT NULL DEFAULT '',
                ocr_used INTEGER NOT NULL DEFAULT 0,
                extraction_method TEXT NOT NULL DEFAULT 'pymupdf',
                created_at TEXT NOT NULL,
                UNIQUE(document_id, page_number)
            );

            CREATE TABLE IF NOT EXISTS document_chunks (
                id TEXT PRIMARY KEY,
                document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                page_number INTEGER NOT NULL,
                chunk_index INTEGER NOT NULL,
                section_heading TEXT DEFAULT '',
                content TEXT NOT NULL,
                embedding_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_chunks_doc ON document_chunks(document_id, page_number, chunk_index);

            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                title TEXT NOT NULL DEFAULT 'New Conversation',
                language TEXT NOT NULL DEFAULT 'en',
                explanation_style TEXT NOT NULL DEFAULT 'simple',
                attached_document_ids_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_conversations_user ON conversations(user_id, updated_at DESC);

            CREATE TABLE IF NOT EXISTS messages (
                id TEXT PRIMARY KEY,
                conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                citations_json TEXT NOT NULL DEFAULT '[]',
                follow_up_chips_json TEXT NOT NULL DEFAULT '[]',
                document_ids_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_messages_conv ON messages(conversation_id, created_at ASC);

            CREATE TABLE IF NOT EXISTS extracted_medical_values (
                id TEXT PRIMARY KEY,
                document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                panel_name TEXT NOT NULL DEFAULT 'General',
                test_name TEXT NOT NULL,
                canonical_test_name TEXT NOT NULL,
                value_numeric REAL,
                value_text TEXT NOT NULL,
                unit TEXT DEFAULT '',
                reference_range TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'unknown',
                page_number INTEGER NOT NULL DEFAULT 1,
                report_date TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS legal_analyses (
                id TEXT PRIMARY KEY,
                document_id TEXT NOT NULL UNIQUE REFERENCES documents(id) ON DELETE CASCADE,
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                parties_json TEXT NOT NULL DEFAULT '[]',
                dates_deadlines_json TEXT NOT NULL DEFAULT '[]',
                obligations_json TEXT NOT NULL DEFAULT '[]',
                clauses_json TEXT NOT NULL DEFAULT '[]',
                disclaimer TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS document_comparisons (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                document_ids_json TEXT NOT NULL DEFAULT '[]',
                language_code TEXT NOT NULL DEFAULT 'en',
                explanation_style TEXT NOT NULL DEFAULT 'simple',
                comparisons_json TEXT NOT NULL DEFAULT '[]',
                warnings_json TEXT NOT NULL DEFAULT '[]',
                summary TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );
            """
        )
        cols = {row[1] for row in conn.execute("PRAGMA table_info(users)").fetchall()}
        if "firebase_uid" not in cols:
            conn.execute("ALTER TABLE users ADD COLUMN firebase_uid TEXT;")
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_firebase_uid "
            "ON users(firebase_uid) WHERE firebase_uid IS NOT NULL;"
        )
        conn.commit()
    finally:
        conn.close()


@contextmanager
def get_db() -> Iterator[sqlite3.Connection]:
    init_db()
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def ensure_user_exists(conn: sqlite3.Connection, user_id: str) -> None:
    """Ensure a user row exists for FK integrity in tests and local flows."""
    conn.execute(
        """
        INSERT OR IGNORE INTO users (id, email, password_hash, full_name, created_at)
        VALUES (?, ?, '', '', datetime('now'))
        """,
        (user_id, f"{user_id}@local.reportvaani"),
    )


def resolve_or_provision_firebase_user(
    conn: sqlite3.Connection,
    *,
    firebase_uid: str,
    email: str | None = None,
    full_name: str | None = None,
    email_verified: bool = False,
) -> str:
    """Map a Firebase UID to an existing SQLite user or provision a new one safely."""
    by_uid = conn.execute(
        "SELECT id FROM users WHERE firebase_uid = ?",
        (firebase_uid,),
    ).fetchone()
    if by_uid:
        return str(by_uid["id"])

    by_id = conn.execute(
        "SELECT id, firebase_uid FROM users WHERE id = ?",
        (firebase_uid,),
    ).fetchone()
    if by_id:
        existing_fb = by_id["firebase_uid"]
        if not existing_fb:
            conn.execute(
                "UPDATE users SET firebase_uid = ? WHERE id = ?",
                (firebase_uid, firebase_uid),
            )
        elif existing_fb != firebase_uid:
            raise ValueError("User record is already linked to a different Firebase UID.")
        return str(by_id["id"])

    clean_email = (email or "").strip().lower()
    clean_name = (full_name or "").strip()
    if clean_email:
        by_email = conn.execute(
            "SELECT id, firebase_uid FROM users WHERE LOWER(email) = ?",
            (clean_email,),
        ).fetchone()
        if by_email:
            existing_fb = by_email["firebase_uid"]
            if existing_fb and existing_fb != firebase_uid:
                raise ValueError("Email is already linked to a different Firebase account.")
            if not existing_fb:
                if not email_verified:
                    raise ValueError(
                        "An existing local account uses this email. Verify your email in Firebase to link it."
                    )
                conn.execute(
                    """
                    UPDATE users
                    SET firebase_uid = ?,
                        full_name = CASE WHEN full_name = '' THEN ? ELSE full_name END
                    WHERE id = ?
                    """,
                    (firebase_uid, clean_name, by_email["id"]),
                )
            return str(by_email["id"])

    fallback_email = clean_email or f"{firebase_uid}@firebase.reportvaani"
    conn.execute(
        """
        INSERT INTO users (id, email, password_hash, full_name, firebase_uid, created_at)
        VALUES (?, ?, '', ?, ?, datetime('now'))
        """,
        (firebase_uid, fallback_email, clean_name, firebase_uid),
    )
    return firebase_uid
