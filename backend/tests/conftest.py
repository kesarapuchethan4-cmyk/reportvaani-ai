import os
import sys
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))


@pytest.fixture(autouse=True)
def isolate_unit_tests(monkeypatch, tmp_path):
    """Ensure unit tests run deterministically offline with an isolated temp SQLite DB."""
    from app.core.config import get_settings

    monkeypatch.setenv("SQLITE_DB_PATH", str(tmp_path / "test_reportvaani.db"))
    monkeypatch.setenv("UPLOADS_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("JWT_SECRET", "test-secret-key-for-unit-tests-32-bytes!")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
