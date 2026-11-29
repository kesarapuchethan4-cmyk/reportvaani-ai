from typing import Any, Dict, List

from app.core.languages import get_language_config
from app.medical.extractor import normalize_unit, parse_reference_bounds


def _build_multilingual_summary(
    comparisons: List[Dict[str, Any]],
    warnings: List[str],
    language_code: str,
    explanation_style: str,
) -> str:
    lang_cfg = get_language_config(language_code)
    changed = [c for c in comparisons if not c["unit_mismatch"] and c["delta"] not in (None, 0, 0.0)]
    mismatched = [c for c in comparisons if c["unit_mismatch"]]

    if language_code == "te":
        parts = [
            f"మీ రిపోర్ట్‌ల పోలిక సారాంశం ({lang_cfg.native_name} • {explanation_style}):",
            f"మొత్తం {len(comparisons)} పరీక్షలు పోల్చబడ్డాయి.",
        ]
        if changed:
            parts.append(
                "మార్పులు కనిపించిన పరీక్షలు: "
                + ", ".join(f"{c['test_name']} ({c['delta']:+g} {c['unit']})" for c in changed)
                + "."
            )
        if mismatched:
            parts.append("యూనిట్లు వేర్వేరుగా ఉన్నందున కొన్ని పరీక్షల సంఖ్యలను పోల్చడం సురక్షితం కాదు.")
        parts.append("దయచేసి ఈ మార్పులను మరియు రిఫరెన్స్ రేంజ్‌లను మీ డాక్టర్‌తో సమీక్షించండి.")
        return " ".join(parts)

    if language_code == "hi":
        parts = [
            f"आपकी रिपोर्ट तुलना का सारांश ({lang_cfg.native_name} • {explanation_style}):",
            f"कुल {len(comparisons)} टेस्ट की तुलना की गई।",
        ]
        if changed:
            parts.append(
                "बदलाव वाले टेस्ट: "
                + ", ".join(f"{c['test_name']} ({c['delta']:+g} {c['unit']})" for c in changed)
                + "।"
            )
        if mismatched:
            parts.append("अलग-अलग यूनिट होने के कारण कुछ टेस्ट की संख्यात्मक तुलना रोकी गई है।")
        parts.append("कृपया इन बदलावों और रेफरेंस रेंज को अपने डॉक्टर से अवश्य दिखाएं।")
        return " ".join(parts)

    parts = [
        f"Comparison summary ({lang_cfg.native_name} • {explanation_style}):",
        f"Analyzed {len(comparisons)} lab parameters across your selected reports.",
    ]
    if changed:
        parts.append(
            "Observed changes: "
            + ", ".join(f"{c['test_name']} ({c['delta']:+g} {c['unit']})" for c in changed)
            + "."
        )
    if warnings:
        parts.append(f"{len(warnings)} unit-compatibility warning(s) flagged.")
    parts.append("Please review all values alongside their reference ranges with your doctor.")
    return " ".join(parts)


def compare_reports_chronologically(
    reports: List[Dict[str, Any]],
    language_code: str = "en",
    explanation_style: str = "simple",
) -> Dict[str, Any]:
    """Compare 2+ reports chronologically with strict unit-compatibility checks."""
    sorted_reports = sorted(
        reports,
        key=lambda r: (r.get("report_date") or r.get("created_at", "")[:10]),
    )

    by_key: Dict[str, List[Dict[str, Any]]] = {}
    for rep in sorted_reports:
        doc_id = rep["document_id"]
        doc_title = rep.get("title", "Report")
        report_date = (rep.get("report_date") or rep.get("created_at", "")[:10])[:10]
        for val in rep.get("values", []):
            norm_key = val.get("normalized_test_key") or val.get("canonical_test_name", "").lower()
            by_key.setdefault(norm_key, []).append(
                {
                    "document_id": doc_id,
                    "title": doc_title,
                    "report_date": report_date,
                    "panel_name": val.get("panel_name", "General"),
                    "test_name": val.get("canonical_test_name") or val.get("test_name") or norm_key,
                    "normalized_test_key": norm_key,
                    "observed_value": val.get("observed_value"),
                    "observed_value_text": val.get("observed_value_text", ""),
                    "unit": normalize_unit(val.get("unit", "")),
                    "reference_range": val.get("reference_range", ""),
                    "status_flag": val.get("status_flag", "unknown"),
                    "page_number": val.get("page_number", 1),
                }
            )

    comparisons: List[Dict[str, Any]] = []
    warnings: List[str] = []

    for norm_key, entries in by_key.items():
        entries.sort(key=lambda e: e["report_date"])
        raw_units = [e["unit"].strip() for e in entries]
        non_empty_units = {u.lower(): u for u in raw_units if u}
        has_missing_unit = any(not u for u in raw_units) and len(entries) >= 2
        unit_mismatch = len(non_empty_units) > 1 or (has_missing_unit and len(non_empty_units) >= 1)

        delta = None
        percent_change = None
        trend = "insufficient_data"

        if unit_mismatch:
            units_display = " vs ".join(non_empty_units.values()) if len(non_empty_units) > 1 else "missing unit"
            msg = f"Cannot safely compare numeric values because units differ ({units_display})."
            warnings.append(f"{entries[0]['test_name']}: {msg}")
            trend = "unit_mismatch"
        elif len(entries) >= 2 and all(e["observed_value"] is not None for e in entries):
            first_v = float(entries[0]["observed_value"])
            last_v = float(entries[-1]["observed_value"])
            delta = round(last_v - first_v, 3)
            if first_v != 0:
                percent_change = round((delta / first_v) * 100.0, 2)
            if delta > 0:
                trend = "increased"
            elif delta < 0:
                trend = "decreased"
            else:
                trend = "unchanged"

        ref_low, ref_high = parse_reference_bounds(entries[-1]["reference_range"])
        comparisons.append(
            {
                "normalized_test_key": norm_key,
                "test_name": entries[0]["test_name"],
                "panel_name": entries[0]["panel_name"],
                "unit": entries[-1]["unit"] if not unit_mismatch else ", ".join(non_empty_units.values()),
                "unit_mismatch": unit_mismatch,
                "unit_compatible": not unit_mismatch,
                "reference_range": entries[-1]["reference_range"],
                "ref_low": ref_low,
                "ref_high": ref_high,
                "previous_value": entries[0]["observed_value_text"] if len(entries) >= 2 else None,
                "current_value": entries[-1]["observed_value_text"],
                "delta": delta,
                "percent_change": percent_change,
                "trend": trend,
                "cited_pages": [{"document_id": e["document_id"], "page_number": e["page_number"]} for e in entries],
                "series": entries,
            }
        )

    summary = _build_multilingual_summary(comparisons, warnings, language_code, explanation_style)
    return {
        "comparisons": comparisons,
        "warnings": warnings,
        "summary": summary,
        "disclaimer": "Trends are informational only. Always review lab changes with a qualified doctor alongside reference ranges.",
    }
