import io
import os
import sys
import pymupdf as fitz
import pytest
from PIL import Image

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.document_processing.extractor import (  # noqa: E402
    MAX_UPLOAD_BYTES,
    UNREADABLE_PAGE_MARKER,
    DocumentValidationError,
    EncryptedDocumentError,
    extract_document_pages,
    validate_upload_file,
)
from app.core.database import get_db  # noqa: E402
from app.document_processing.indexer import chunk_pages, index_document, local_doc_store  # noqa: E402


def _run_coro(coro):
    try:
        while True:
            coro.send(None)
    except StopIteration as exc:
        return exc.value


def _make_pdf_bytes(page_texts, password: str | None = None) -> bytes:
    doc = fitz.open()
    for text in page_texts:
        page = doc.new_page()
        page.insert_textbox(fitz.Rect(50, 50, 550, 750), text)
    if password:
        data = doc.tobytes(
            encryption=fitz.PDF_ENCRYPT_AES_256,
            user_pw=password,
            owner_pw="owner-" + password,
        )
    else:
        data = doc.tobytes()
    doc.close()
    return data


def _make_blank_png_bytes() -> bytes:
    img = Image.new("RGB", (200, 100), color=(255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_digital_pdf_page_extraction():
    p1 = "COMPLETE BLOOD COUNT (CBC)\nHemoglobin: 13.5 g/dL (Reference Range: 13.0 - 17.0 g/dL)\nWBC Count: 6800 /uL"
    p2 = "LIPID PROFILE\nTotal Cholesterol: 185 mg/dL (Desirable < 200 mg/dL)\nHDL Cholesterol: 48 mg/dL"
    pdf_bytes = _make_pdf_bytes([p1, p2])

    ext, pages = extract_document_pages("lab_report.pdf", pdf_bytes)
    assert ext == ".pdf"
    assert len(pages) == 2
    assert pages[0].page_number == 1
    assert "Hemoglobin: 13.5 g/dL" in pages[0].text
    assert pages[0].ocr_used is False
    assert pages[1].page_number == 2
    assert "Total Cholesterol: 185 mg/dL" in pages[1].text


def test_encrypted_pdf_rejected():
    pdf_bytes = _make_pdf_bytes(["Confidential medical report"], password="secret123")
    with pytest.raises(EncryptedDocumentError) as exc_info:
        extract_document_pages("locked.pdf", pdf_bytes)
    assert "Password-protected PDFs cannot be processed" in str(exc_info.value)


def test_image_ocr_extraction_and_blank_fallback(monkeypatch):
    png_bytes = _make_blank_png_bytes()

    # Case 1: Tesseract returns text
    monkeypatch.setattr(
        "app.document_processing.extractor.pytesseract.image_to_string",
        lambda _img: "HbA1c: 6.4 %\nFasting Glucose: 112 mg/dL",
    )
    ext, pages = extract_document_pages("scan.png", png_bytes)
    assert ext == ".png"
    assert len(pages) == 1
    assert pages[0].ocr_used is True
    assert pages[0].extraction_method == "ocr"
    assert "HbA1c: 6.4 %" in pages[0].text

    # Case 2: Blank / unreadable image -> explicit marker, never fabricated
    monkeypatch.setattr(
        "app.document_processing.extractor.pytesseract.image_to_string",
        lambda _img: "   \n  ",
    )
    _, blank_pages = extract_document_pages("blank.png", png_bytes)
    assert blank_pages[0].text == UNREADABLE_PAGE_MARKER
    assert blank_pages[0].extraction_method == "ocr_empty"


def test_oversized_and_unsupported_file_rejection():
    with pytest.raises(DocumentValidationError) as exc_ext:
        validate_upload_file("script.exe", "application/octet-stream", b"MZ")
    assert "Unsupported file format" in str(exc_ext.value)

    oversized = b"x" * (MAX_UPLOAD_BYTES + 1)
    with pytest.raises(DocumentValidationError) as exc_size:
        validate_upload_file("huge.pdf", "application/pdf", oversized)
    assert "20 MB" in str(exc_size.value)


def test_semantic_chunking_and_local_indexing():
    local_doc_store.clear()
    long_text = ("Hemoglobin is 13.5 g/dL (Reference Range: 13.0 - 17.0 g/dL). " * 30).strip()
    pdf_bytes = _make_pdf_bytes([long_text])
    _, pages = extract_document_pages("cbc.pdf", pdf_bytes)
    chunks = chunk_pages(pages, chunk_size=800, overlap=150)
    assert len(chunks) >= 2
    assert all(c.page_number == 1 for c in chunks)

    result = _run_coro(
        index_document(
            document_id="doc-test-1",
            user_id="user-1",
            filename="cbc.pdf",
            file_type="pdf",
            file_size=len(pdf_bytes),
            storage_path="user-1/doc-test-1/cbc.pdf",
            pages=pages,
        )
    )
    assert result["status"] == "completed"
    assert result["document_category"] == "medical"
    with get_db() as conn:
        doc_row = conn.execute("SELECT id FROM documents WHERE id = ?", ("doc-test-1",)).fetchone()
        chunk_rows = conn.execute("SELECT id FROM document_chunks WHERE document_id = ?", ("doc-test-1",)).fetchall()
    assert doc_row is not None
    assert len(chunk_rows) == len(chunks)
