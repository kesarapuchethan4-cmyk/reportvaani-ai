import io
import os
import re
from dataclasses import dataclass
from typing import List, Optional, Tuple

import pymupdf as fitz
from docx import Document as DocxDocument
from PIL import Image, ImageOps
import pytesseract

ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png", ".webp", ".docx", ".txt"}
ALLOWED_MIME_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "text/plain",
    "application/octet-stream",  # Some browsers send this for .docx/.txt
}
MAX_UPLOAD_BYTES = 20 * 1024 * 1024  # 20 MB
UNREADABLE_PAGE_MARKER = "[UNREADABLE OR BLANK PAGE]"


class DocumentValidationError(ValueError):
    """Raised when an uploaded file fails format, MIME, or size checks."""


class EncryptedDocumentError(ValueError):
    """Raised when an uploaded PDF is password-protected or encrypted."""


@dataclass
class ExtractedPage:
    page_number: int
    text: str
    ocr_used: bool
    extraction_method: str  # 'pymupdf' | 'ocr' | 'ocr_empty' | 'docx' | 'txt'
    section_heading: str = ""


def validate_upload_file(
    filename: str,
    content_type: Optional[str],
    data: bytes,
    max_bytes: int = MAX_UPLOAD_BYTES,
) -> str:
    """Validate extension, MIME type, non-empty payload, and 20 MB limit. Returns lowercase extension."""
    if not filename:
        raise DocumentValidationError("Filename is required.")

    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise DocumentValidationError(
            f"Unsupported file format '{ext or 'unknown'}'. Allowed formats: PDF, JPG, JPEG, PNG, DOCX, TXT."
        )

    if content_type:
        mime = content_type.split(";")[0].strip().lower()
        if mime and mime not in ALLOWED_MIME_TYPES:
            raise DocumentValidationError(
                f"Unsupported MIME type '{mime}'. Allowed formats: PDF, JPG, JPEG, PNG, DOCX, TXT."
            )

    if not data:
        raise DocumentValidationError("Uploaded file is empty.")

    if len(data) > max_bytes:
        raise DocumentValidationError(
            f"File exceeds the {max_bytes // (1024 * 1024)} MB maximum upload limit."
        )

    return ext


def _detect_heading(text: str) -> str:
    for line in text.splitlines():
        clean = line.strip()
        if 3 <= len(clean) <= 80 and not clean.endswith("."):
            return clean
    return ""


def _preprocess_image_for_ocr(img: Image.Image) -> Image.Image:
    gray = ImageOps.grayscale(img)
    return ImageOps.autocontrast(gray)


def _run_ocr_on_image(img: Image.Image, raw_bytes: Optional[bytes] = None, mime_type: str = "image/png") -> Tuple[str, str]:
    """Run Tesseract OCR first, then Gemini Vision fallback for scanned/complex images."""
    processed = _preprocess_image_for_ocr(img)
    ocr_text = ""
    try:
        ocr_text = re.sub(r"\n{3,}", "\n\n", pytesseract.image_to_string(processed)).strip()
    except Exception:
        ocr_text = ""

    if len(ocr_text) >= 20:
        return ocr_text, "ocr"

    # Try configured multimodal Vision extraction (Gemini or OpenAI) when available
    try:
        from app.providers.llm import LLMProvider
        llm = LLMProvider()
        if llm.is_configured:
            img_bytes = raw_bytes
            if img_bytes is None:
                buf = io.BytesIO()
                img.save(buf, format="PNG")
                img_bytes = buf.getvalue()
                mime_type = "image/png"
            vision_text = llm.extract_image_text_sync(img_bytes, mime_type=mime_type)
            if vision_text:
                return vision_text, f"{llm.provider_name}_vision"
    except Exception:
        pass

    if ocr_text:
        return ocr_text, "ocr"
    return "", "ocr_empty"


def _format_tables_markdown(page: fitz.Page) -> str:
    """Extract tables via PyMuPDF and format as Markdown if present."""
    try:
        finder = page.find_tables()
        tables = finder.tables if finder else []
    except Exception:
        return ""

    md_blocks: List[str] = []
    for tbl in tables:
        try:
            rows = tbl.extract()
            if not rows or len(rows) < 2:
                continue
            cleaned_rows = [
                [str(cell or "").replace("\n", " ").strip() for cell in row]
                for row in rows
            ]
            header = "| " + " | ".join(cleaned_rows[0]) + " |"
            sep = "| " + " | ".join(["---"] * len(cleaned_rows[0])) + " |"
            body = "\n".join("| " + " | ".join(r) + " |" for r in cleaned_rows[1:])
            md_blocks.append(f"{header}\n{sep}\n{body}")
        except Exception:
            continue
    return "\n\n".join(md_blocks)


def _extract_pdf_pages(data: bytes) -> List[ExtractedPage]:
    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise DocumentValidationError(f"Could not open PDF file: {exc}") from exc

    try:
        if doc.is_encrypted:
            raise EncryptedDocumentError(
                "Password-protected PDFs cannot be processed. Please unlock the PDF and upload again."
            )

        pages: List[ExtractedPage] = []
        for idx in range(len(doc)):
            page = doc[idx]
            page_num = idx + 1
            raw_text = (page.get_text("text") or "").strip()
            tables_md = _format_tables_markdown(page)
            combined = raw_text
            if tables_md and tables_md not in raw_text:
                combined = f"{raw_text}\n\n{tables_md}".strip() if raw_text else tables_md

            if len(raw_text) >= 40:
                pages.append(
                    ExtractedPage(
                        page_number=page_num,
                        text=combined,
                        ocr_used=False,
                        extraction_method="pymupdf",
                        section_heading=_detect_heading(combined),
                    )
                )
            else:
                pix = page.get_pixmap(dpi=250)
                png_bytes = pix.tobytes("png")
                img = Image.open(io.BytesIO(png_bytes))
                ocr_text, method = _run_ocr_on_image(img, raw_bytes=png_bytes, mime_type="image/png")
                if ocr_text:
                    pages.append(
                        ExtractedPage(
                            page_number=page_num,
                            text=ocr_text,
                            ocr_used=True,
                            extraction_method=method,
                            section_heading=_detect_heading(ocr_text),
                        )
                    )
                else:
                    pages.append(
                        ExtractedPage(
                            page_number=page_num,
                            text=UNREADABLE_PAGE_MARKER,
                            ocr_used=True,
                            extraction_method="ocr_empty",
                            section_heading="",
                        )
                    )
        return pages
    finally:
        doc.close()


def _extract_image_page(data: bytes, ext: str = ".png") -> List[ExtractedPage]:
    try:
        img = Image.open(io.BytesIO(data))
    except Exception as exc:
        raise DocumentValidationError(f"Could not open image file: {exc}") from exc

    mime_map = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
    ocr_text, method = _run_ocr_on_image(img, raw_bytes=data, mime_type=mime_map.get(ext, "image/png"))
    if ocr_text:
        return [
            ExtractedPage(
                page_number=1,
                text=ocr_text,
                ocr_used=True,
                extraction_method=method,
                section_heading=_detect_heading(ocr_text),
            )
        ]
    return [
        ExtractedPage(
            page_number=1,
            text=UNREADABLE_PAGE_MARKER,
            ocr_used=True,
            extraction_method="ocr_empty",
            section_heading="",
        )
    ]


def _extract_docx_pages(data: bytes) -> List[ExtractedPage]:
    try:
        doc = DocxDocument(io.BytesIO(data))
    except Exception as exc:
        raise DocumentValidationError(f"Could not open DOCX file: {exc}") from exc

    paragraphs = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip().replace("\n", " ") for c in row.cells]
            if any(cells):
                paragraphs.append("| " + " | ".join(cells) + " |")

    full_text = "\n\n".join(paragraphs).strip() or UNREADABLE_PAGE_MARKER
    method = "docx" if full_text != UNREADABLE_PAGE_MARKER else "ocr_empty"
    return [
        ExtractedPage(
            page_number=1,
            text=full_text,
            ocr_used=False,
            extraction_method=method,
            section_heading=_detect_heading(full_text),
        )
    ]


def _extract_txt_pages(data: bytes) -> List[ExtractedPage]:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("latin-1", errors="replace")
    clean = text.strip() or UNREADABLE_PAGE_MARKER
    method = "txt" if clean != UNREADABLE_PAGE_MARKER else "ocr_empty"
    return [
        ExtractedPage(
            page_number=1,
            text=clean,
            ocr_used=False,
            extraction_method=method,
            section_heading=_detect_heading(clean),
        )
    ]


def extract_document_pages(filename: str, data: bytes) -> Tuple[str, List[ExtractedPage]]:
    """Extract page-by-page text from PDF, image, DOCX, or TXT. Returns (file_ext, pages)."""
    ext = os.path.splitext(filename)[1].lower()
    if ext == ".pdf":
        return ext, _extract_pdf_pages(data)
    if ext in {".jpg", ".jpeg", ".png", ".webp"}:
        return ext, _extract_image_page(data, ext=ext)
    if ext == ".docx":
        return ext, _extract_docx_pages(data)
    if ext == ".txt":
        return ext, _extract_txt_pages(data)
    raise DocumentValidationError(f"Unsupported file extension: {ext}")
