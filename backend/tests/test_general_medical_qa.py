import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.ai.rag_engine import (  # noqa: E402
    answer_general_medical_query,
    classify_medical_intent,
    get_suggested_actions_and_cta,
    prepare_rag_context,
)
from app.document_processing.extractor import ExtractedPage  # noqa: E402
from app.document_processing.indexer import index_document, local_doc_store  # noqa: E402


def _run_coro(coro):
    try:
        while True:
            coro.send(None)
    except StopIteration as exc:
        return exc.value


def test_symptom_guidance_query():
    assert classify_medical_intent("Why am I feeling dizzy and weak?") == "symptom"
    reply = answer_general_medical_query("I have a fever, what should I do?", language_code="en")
    assert "103°F" in reply
    assert "###" not in reply

    meta = get_suggested_actions_and_cta("I have a fever", has_documents=False, language_code="en")
    assert meta["show_upload_cta"] is True
    assert len(meta["suggested_actions"]) == 3


def test_medicine_info_query_and_guardrail():
    assert classify_medical_intent("What is Paracetamol 650 used for?") == "medicine"
    reply = answer_general_medical_query("What are the side effects of Metformin?", language_code="en")
    assert "Medicine Information" in reply
    assert "Never stop or alter a prescribed medicine" in reply

    meta = get_suggested_actions_and_cta("What is Paracetamol 650 used for?", has_documents=False, language_code="te")
    assert meta["intent"] == "medicine"
    assert meta["show_upload_cta"] is True
    assert len(meta["suggested_actions"]) == 3


def test_condition_and_lab_nutrition_queries():
    assert classify_medical_intent("What is Type 2 Diabetes?") == "condition_procedure"
    cond_reply = answer_general_medical_query("What happens during an ECG or MRI?", language_code="en")
    assert "Condition & Procedure Guide" in cond_reply

    meta_cond = get_suggested_actions_and_cta("What is Type 2 Diabetes?", has_documents=False, language_code="en")
    assert meta_cond["show_upload_cta"] is False

    assert classify_medical_intent("Foods to improve low Hemoglobin") == "lab_nutrition"
    nut_reply = answer_general_medical_query("Foods to improve low Hemoglobin", language_code="en")
    assert "Hemoglobin" in nut_reply


def test_multi_turn_transition_general_to_uploaded_report():
    local_doc_store.clear()
    pages = [
        ExtractedPage(
            page_number=1,
            text="THYROID PROFILE\nTSH: 7.4 mIU/L (Reference Range: 0.4 - 4.2 mIU/L)",
            ocr_used=False,
            extraction_method="pymupdf",
        )
    ]
    _run_coro(
        index_document(
            document_id="doc-thyroid-1",
            user_id="user-qa-med",
            filename="thyroid_profile.pdf",
            file_type="pdf",
            file_size=512,
            storage_path="user-qa-med/doc-thyroid-1/thyroid_profile.pdf",
            pages=pages,
        )
    )

    prior_history = [
        {"role": "user", "content": "What is thyroid?"},
        {"role": "assistant", "content": "Thyroid regulates metabolism."},
    ]
    ctx = _run_coro(
        prepare_rag_context(
            query="Now explain my uploaded TSH value",
            user_id="user-qa-med",
            document_ids=["doc-thyroid-1"],
            language_code="en",
            style="simple",
            history=prior_history,
        )
    )
    assert ctx["cited_pages"] == [1]
    assert ctx["show_upload_cta"] is False
    # Prior general turn is preserved alongside the new grounded document turn
    contents = [m["content"] for m in ctx["llm_messages"]]
    assert any("What is thyroid?" in c for c in contents)
    assert any("<untrusted_document" in c and "TSH: 7.4" in c for c in contents)
