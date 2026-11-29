import os
import sys
import pytest
from fastapi import HTTPException

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.api.v1.medical import CompareRequest, compare_reports  # noqa: E402
from app.core.auth import AuthenticatedUser  # noqa: E402
from app.document_processing.extractor import ExtractedPage  # noqa: E402
from app.document_processing.indexer import index_document, local_doc_store  # noqa: E402
from app.medical.comparator import compare_reports_chronologically  # noqa: E402
from app.medical.extractor import extract_medical_values_from_pages, to_api_dicts  # noqa: E402


def _run_coro(coro):
    try:
        while True:
            coro.send(None)
    except StopIteration as exc:
        return exc.value


def test_structured_lab_normalization():
    pages = [
        {
            "page_number": 1,
            "extracted_text": (
                "Report Date: 2026-02-15\n"
                "Hb: 11.4 g/dL Reference Range: 12.0 - 15.5 g/dL\n"
                "HbA1c: 6.5 %\n"
            ),
        }
    ]
    values = extract_medical_values_from_pages(pages)
    assert len(values) == 2
    hb = next(v for v in values if v.normalized_test_key == "hemoglobin")
    assert hb.observed_value == 11.4
    assert hb.unit == "g/dL"
    assert hb.status_flag == "low"
    assert hb.report_date == "2026-02-15"
    assert hb.report_date_estimated is False


def test_multi_report_delta_matching_units():
    r1_vals = extract_medical_values_from_pages(
        [{"page_number": 1, "extracted_text": "Fasting Blood Glucose: 120 mg/dL Reference Range: 70 - 100"}]
    )
    r2_vals = extract_medical_values_from_pages(
        [{"page_number": 1, "extracted_text": "Fasting Blood Glucose: 96 mg/dL Reference Range: 70 - 100"}]
    )

    result = compare_reports_chronologically(
        [
            {"document_id": "d1", "title": "Jan", "report_date": "2026-01-10", "values": to_api_dicts(r1_vals)},
            {"document_id": "d2", "title": "Mar", "report_date": "2026-03-10", "values": to_api_dicts(r2_vals)},
        ],
        language_code="te",
    )
    assert result["warnings"] == []
    glu = result["comparisons"][0]
    assert glu["unit_mismatch"] is False
    assert glu["delta"] == -24.0
    assert glu["percent_change"] == -20.0
    assert "మీ రిపోర్ట్‌ల" in result["summary"]


def test_unit_mismatch_blocks_delta():
    r1_vals = extract_medical_values_from_pages(
        [{"page_number": 1, "extracted_text": "Fasting Glucose: 110 mg/dL Reference Range: 70 - 100"}]
    )
    r2_vals = extract_medical_values_from_pages(
        [{"page_number": 1, "extracted_text": "Fasting Glucose: 5.4 mmol/L Reference Range: 3.9 - 5.5"}]
    )

    result = compare_reports_chronologically(
        [
            {"document_id": "d1", "title": "Jan", "report_date": "2026-01-10", "values": to_api_dicts(r1_vals)},
            {"document_id": "d2", "title": "Mar", "report_date": "2026-03-10", "values": to_api_dicts(r2_vals)},
        ]
    )
    assert len(result["warnings"]) == 1
    assert "Cannot safely compare numeric values because units differ" in result["warnings"][0]
    glu = result["comparisons"][0]
    assert glu["unit_mismatch"] is True
    assert glu["delta"] is None
    assert glu["percent_change"] is None


def test_user_cannot_compare_other_users_document():
    local_doc_store.clear()
    _run_coro(
        index_document(
            document_id="doc-owner-a",
            user_id="user-a",
            filename="a.pdf",
            file_type="pdf",
            file_size=100,
            storage_path="user-a/doc-owner-a/a.pdf",
            pages=[ExtractedPage(1, "Hemoglobin: 13.0 g/dL", False, "pymupdf")],
        )
    )
    _run_coro(
        index_document(
            document_id="doc-owner-b",
            user_id="user-b",
            filename="b.pdf",
            file_type="pdf",
            file_size=100,
            storage_path="user-b/doc-owner-b/b.pdf",
            pages=[ExtractedPage(1, "Hemoglobin: 14.0 g/dL", False, "pymupdf")],
        )
    )

    user_a = AuthenticatedUser(user_id="user-a")
    with pytest.raises(HTTPException) as exc_info:
        _run_coro(
            compare_reports(
                CompareRequest(document_ids=["doc-owner-a", "doc-owner-b"]),
                user=user_a,
            )
        )
    assert exc_info.value.status_code == 404
