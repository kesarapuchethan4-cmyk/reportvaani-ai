import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.legal.analyzer import LEGAL_DISCLAIMER, analyze_legal_pages  # noqa: E402
from app.medical.comparator import compare_reports_chronologically  # noqa: E402
from app.medical.extractor import extract_medical_values_from_pages, to_api_dicts  # noqa: E402
from app.providers.speech import SpeechProvider  # noqa: E402


def _run_coro(coro):
    try:
        while True:
            coro.send(None)
    except StopIteration as exc:
        return exc.value


def test_speech_capabilities_fallback(monkeypatch):
    async def _fake_edge_tts(text, language_code="en", voice_gender="female", speed=1.0):
        return {
            "configured": True,
            "provider": "edge_tts",
            "voice": "te-IN-ShrutiNeural",
            "audio_base64": "TVAz",
            "mime_type": "audio/mpeg",
            "cleaned_text": text,
        }

    monkeypatch.setattr("app.providers.speech.synthesize_with_edge_tts", _fake_edge_tts)
    provider = SpeechProvider()
    caps = provider.get_capabilities()
    assert caps["web_speech_fallback"] is True
    assert caps["active_provider"] in {"edge", "web_speech", "bhashini", "sarvam"}

    tts = _run_coro(provider.synthesize("Hello", language="te", rate=1.0))
    assert tts["provider"] == "edge_tts"
    assert tts["audio_base64"] == "TVAz"


def test_medical_extraction_and_unit_mismatch_guard():
    pages_jan = [
        {
            "page_number": 1,
            "extracted_text": (
                "Hemoglobin: 11.5 g/dL Reference Range: 12.0 - 15.5 g/dL\n"
                "Fasting Glucose: 110 mg/dL Reference Range: 70 - 100 mg/dL\n"
                "HbA1c: 6.4 %\n"
            ),
        }
    ]
    pages_mar_compatible = [
        {
            "page_number": 1,
            "extracted_text": (
                "Hemoglobin: 12.8 g/dL Reference Range: 12.0 - 15.5 g/dL\n"
                "Fasting Glucose: 96 mg/dL Reference Range: 70 - 100 mg/dL\n"
            ),
        }
    ]
    pages_mar_mismatch = [
        {
            "page_number": 1,
            "extracted_text": "Fasting Glucose: 5.3 mmol/L Reference Range: 3.9 - 5.5 mmol/L\n",
        }
    ]

    vals_jan = extract_medical_values_from_pages(pages_jan)
    assert len(vals_jan) == 3
    hb = next(v for v in vals_jan if v.normalized_test_key == "hemoglobin")
    assert hb.status_flag == "low"
    hba1c = next(v for v in vals_jan if v.normalized_test_key == "hba1c")
    assert hba1c.status_flag == "unknown"

    vals_mar_ok = extract_medical_values_from_pages(pages_mar_compatible)
    comp_ok = compare_reports_chronologically(
        [
            {"document_id": "d1", "title": "Jan", "report_date": "2026-01-10", "values": to_api_dicts(vals_jan)},
            {"document_id": "d2", "title": "Mar", "report_date": "2026-03-10", "values": to_api_dicts(vals_mar_ok)},
        ]
    )
    assert comp_ok["warnings"] == []
    hb_comp = next(c for c in comp_ok["comparisons"] if c["normalized_test_key"] == "hemoglobin")
    assert hb_comp["unit_compatible"] is True
    assert hb_comp["trend"] == "increased"

    vals_mar_bad = extract_medical_values_from_pages(pages_mar_mismatch)
    comp_bad = compare_reports_chronologically(
        [
            {"document_id": "d1", "title": "Jan", "report_date": "2026-01-10", "values": to_api_dicts(vals_jan)},
            {"document_id": "d3", "title": "Mar Mismatch", "report_date": "2026-03-10", "values": to_api_dicts(vals_mar_bad)},
        ]
    )
    assert len(comp_bad["warnings"]) == 1
    glu_comp = next(c for c in comp_bad["comparisons"] if c["normalized_test_key"] == "fasting_blood_glucose")
    assert glu_comp["unit_compatible"] is False
    assert glu_comp["trend"] == "unit_mismatch"


def test_legal_document_analyzer():
    pages = [
        {
            "page_number": 1,
            "extracted_text": (
                "RENTAL AGREEMENT\n"
                "Between Landlord: Ramesh Rao and Tenant: Sita Devi\n"
                "1. The Tenant shall pay monthly rent on or before 05/04/2026.\n"
                "2. Notice period of 30 days must be given before vacating.\n"
            ),
        }
    ]
    analysis = analyze_legal_pages(pages)
    assert analysis["disclaimer"] == LEGAL_DISCLAIMER
    assert len(analysis["parties"]) >= 1
    assert len(analysis["dates_deadlines"]) == 1
    assert len(analysis["obligations"]) >= 1
    assert len(analysis["clauses"]) >= 1
    assert analysis["clauses"][0]["citation"] == "[Page 1]"
