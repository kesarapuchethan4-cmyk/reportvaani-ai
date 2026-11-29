import io
import os
import sys
import pymupdf as fitz
from docx import Document as DocxDocument

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.ai.rag_engine import prepare_rag_context  # noqa: E402
from app.document_processing.extractor import extract_document_pages  # noqa: E402
from app.document_processing.indexer import index_document, local_doc_store  # noqa: E402
from app.medical.extractor import inspect_medical_report  # noqa: E402


def _run_coro(coro):
    try:
        while True:
            coro.send(None)
    except StopIteration as exc:
        return exc.value


def _make_pdf(pages_text):
    doc = fitz.open()
    for txt in pages_text:
        p = doc.new_page()
        p.insert_textbox(fitz.Rect(50, 50, 545, 780), txt)
    data = doc.tobytes()
    doc.close()
    return data


def test_markdown_table_layout_and_missing_ranges():
    pages = [
        {
            "page_number": 1,
            "extracted_text": (
                "LIVER & RENAL PANEL\n"
                "| Test Name | Result | Unit | Reference Range | Flag |\n"
                "| --- | --- | --- | --- | --- |\n"
                "| Bilirubin Total | 1.9 | mg/dL | 0.2 - 1.2 | High |\n"
                "| Serum Potassium | 4.3 | mEq/L | 3.5 - 5.1 | Normal |\n"
                "| Uric Acid | 7.8 | | | |\n"
            ),
        }
    ]
    report = inspect_medical_report(pages)
    assert report["report_type"] == "diagnostic_lab_report"
    assert len(report["values"]) == 3

    bili = next(v for v in report["values"] if v["test_name"] == "Bilirubin Total")
    assert bili["observed_value"] == 1.9
    assert bili["unit"] == "mg/dL"
    assert bili["status_flag"] == "high"
    assert bili["page_number"] == 1

    uric = next(v for v in report["values"] if v["test_name"] == "Uric Acid")
    assert uric["status_flag"] == "unknown"  # Missing range -> never guessed
    assert "Uric Acid" in report["missing_ranges"]
    assert "Uric Acid" in report["missing_units"]


def test_columnar_layout_and_unfamiliar_tests():
    pages = [
        {
            "page_number": 1,
            "extracted_text": (
                "SPECIALIZED BIOMARKER PANEL\n"
                "Vitamin D (25-OH)    18.5    ng/mL    30.0 - 100.0    Low\n"
                "Serum Ferritin    45    ng/mL    20 - 250    Normal\n"
                "XYZ-Novel Biomarker    14.2    U/L\n"
            ),
        }
    ]
    report = inspect_medical_report(pages)
    names = {v["test_name"] for v in report["values"]}
    assert "Vitamin D (25-OH)" in names
    assert "Serum Ferritin" in names
    assert "XYZ-Novel Biomarker" in names
    assert "XYZ-Novel Biomarker" in report["unfamiliar_tests"]

    vit_d = next(v for v in report["values"] if v["test_name"] == "Vitamin D (25-OH)")
    assert vit_d["status_flag"] == "low"
    assert vit_d["unit"] == "ng/mL"

    novel = next(v for v in report["values"] if v["test_name"] == "XYZ-Novel Biomarker")
    assert novel["status_flag"] == "unknown"


def test_mixed_readable_and_unreadable_pdf_pages():
    local_doc_store.clear()
    pdf_bytes = _make_pdf([
        "THYROID PANEL\nTSH: 6.8 mIU/L (Reference Range: 0.4 - 4.2) [High]",
        "",  # Blank/unreadable second page
    ])
    _, pages = extract_document_pages("mixed_thyroid.pdf", pdf_bytes)
    assert len(pages) == 2
    assert pages[0].page_number == 1
    assert pages[1].page_number == 2
    assert "[UNREADABLE" in pages[1].text

    report = inspect_medical_report([{"page_number": p.page_number, "extracted_text": p.text} for p in pages])
    assert report["unreadable_pages"] == [2]
    assert report["values"][0]["status_flag"] == "high"


def test_docx_discharge_summary_and_multilingual_rag_grounding():
    local_doc_store.clear()
    doc = DocxDocument()
    doc.add_paragraph("DISCHARGE SUMMARY")
    doc.add_paragraph("Serum Creatinine: 1.6 mg/dL (Reference Range: 0.7 - 1.3)")
    doc.add_paragraph("Unfamiliar Assay Q99: 42 U/L")
    buf = io.BytesIO()
    doc.save(buf)

    _, pages = extract_document_pages("discharge.docx", buf.getvalue())
    _run_coro(
        index_document(
            document_id="doc-var-docx",
            user_id="user-var",
            filename="discharge.docx",
            file_type="docx",
            file_size=len(buf.getvalue()),
            storage_path="user-var/doc-var-docx/discharge.docx",
            pages=pages,
        )
    )

    for lang in ("te", "hi", "ta", "en"):
        ctx = _run_coro(
            prepare_rag_context(
                query="Explain all findings in this report",
                user_id="user-var",
                document_ids=["doc-var-docx"],
                language_code=lang,
                style="simple",
                history=[],
            )
        )
        assert ctx["cited_pages"] == [1]
        sys_msg = ctx["llm_messages"][0]["content"]
        user_msg = ctx["llm_messages"][-1]["content"]
        assert "unfamiliar or specialized tests" in sys_msg
        assert "NEVER fill gaps by guessing" in sys_msg
        assert "Unfamiliar Assay Q99: 42 U/L" in user_msg
        assert "Serum Creatinine: 1.6 mg/dL" in user_msg
