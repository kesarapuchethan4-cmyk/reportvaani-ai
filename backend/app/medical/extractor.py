from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import re
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class ExtractedLabValue:
    panel_name: str
    test_name: str
    normalized_test_key: str
    canonical_test_name: str
    observed_value: Optional[float]
    observed_value_text: str
    unit: str
    reference_range: str
    status_flag: str  # 'normal' | 'high' | 'low' | 'borderline' | 'unknown'
    report_date: str
    report_date_estimated: bool
    page_number: int
    is_familiar: bool = True


# (panel_name, normalized_test_key, canonical_display_name, aliases)
TEST_CATALOG: List[Tuple[str, str, str, Tuple[str, ...]]] = [
    ("CBC", "hemoglobin", "Hemoglobin", ("hemoglobin", "haemoglobin", "hb")),
    ("CBC", "wbc_count", "WBC Count", ("wbc count", "wbc", "total leukocyte count", "tlc")),
    ("CBC", "platelet_count", "Platelets", ("platelet count", "platelets", "plt")),
    ("Blood Sugar", "fasting_blood_glucose", "Fasting Blood Glucose", ("fasting blood glucose", "fasting glucose", "fasting blood sugar", "fbs")),
    ("Blood Sugar", "hba1c", "HbA1c", ("hba1c", "glycated hemoglobin")),
    ("Lipid Profile", "total_cholesterol", "Total Cholesterol", ("total cholesterol", "cholesterol")),
    ("Lipid Profile", "hdl_cholesterol", "HDL Cholesterol", ("hdl cholesterol", "hdl")),
    ("Lipid Profile", "ldl_cholesterol", "LDL Cholesterol", ("ldl cholesterol", "ldl")),
    ("Lipid Profile", "triglycerides", "Triglycerides", ("triglycerides", "tg")),
    ("Thyroid Function", "tsh", "TSH", ("tsh", "thyroid stimulating hormone")),
    ("LFT", "sgot_ast", "SGOT (AST)", ("sgot", "ast")),
    ("LFT", "sgpt_alt", "SGPT (ALT)", ("sgpt", "alt")),
    ("KFT", "serum_creatinine", "Serum Creatinine", ("serum creatinine", "creatinine")),
    ("KFT", "blood_urea", "Blood Urea", ("blood urea", "urea")),
    ("Urine Routine", "urine_glucose", "Urine Glucose", ("urine glucose", "urine sugar")),
]

UNIT_NORMALIZATION = {
    "g/dl": "g/dL",
    "gm/dl": "g/dL",
    "mg/dl": "mg/dL",
    "mmol/l": "mmol/L",
    "ng/ml": "ng/mL",
    "pg/ml": "pg/mL",
    "ug/dl": "ug/dL",
    "meq/l": "mEq/L",
    "%": "%",
    "/ul": "/uL",
    "cells/cumm": "/uL",
    "u/l": "U/L",
    "iu/l": "U/L",
    "uiu/ml": "uIU/mL",
    "miu/l": "mIU/L",
    "mg/l": "mg/L",
}

_METADATA_PREFIXES = (
    "patient", "name", "age", "sex", "gender", "report date", "sample", "collected",
    "received", "referred", "doctor", "dr.", "hospital", "clinic", "lab id", "uhid",
    "page ", "note:", "disclaimer", "date:", "phone", "address", "age/sex",
)

_TABLE_HEADER_TOKENS = {"test", "test name", "parameter", "investigation", "analyte"}


def normalize_unit(unit: str) -> str:
    clean = unit.strip()
    return UNIT_NORMALIZATION.get(clean.lower(), clean)


def parse_reference_bounds(ref_range: str) -> Tuple[Optional[float], Optional[float]]:
    if not ref_range:
        return None, None
    range_match = re.search(r"(\d+(?:,\d+)*(?:\.\d+)?)\s*[-–to]+\s*(\d+(?:,\d+)*(?:\.\d+)?)", ref_range)
    if range_match:
        return float(range_match.group(1).replace(",", "")), float(range_match.group(2).replace(",", ""))
    lt_match = re.search(r"<\s*(\d+(?:,\d+)*(?:\.\d+)?)", ref_range)
    if lt_match:
        return 0.0, float(lt_match.group(1).replace(",", ""))
    return None, None


def _evaluate_against_range(value: Optional[float], ref_range: str, printed_flag: str = "") -> str:
    if value is not None and ref_range:
        low, high = parse_reference_bounds(ref_range)
        if low is not None and high is not None:
            if value < low:
                return "low"
            if value > high:
                return "high"
            span = max(0.001, high - low)
            if (value - low) <= 0.05 * span or (high - value) <= 0.05 * span:
                return "borderline"
            return "normal"

    pf = printed_flag.strip().lower()
    if pf in {"h", "high"}:
        return "high"
    if pf in {"l", "low"}:
        return "low"
    if pf in {"n", "normal"}:
        return "normal"
    return "unknown"


def extract_report_date_from_pages(pages: List[Dict[str, Any]], fallback_date: Optional[str] = None) -> Tuple[str, bool]:
    """Extract ISO YYYY-MM-DD date from report header, or return fallback flagged as estimated."""
    combined = "\n".join((p.get("extracted_text") or "")[:600] for p in pages[:2])
    iso_match = re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", combined)
    if iso_match:
        return iso_match.group(1), False

    dmy_match = re.search(r"\b(\d{1,2})[/-](\d{1,2})[/-](20\d{2})\b", combined)
    if dmy_match:
        d, m, y = int(dmy_match.group(1)), int(dmy_match.group(2)), int(dmy_match.group(3))
        if 1 <= m <= 12 and 1 <= d <= 31:
            return f"{y:04d}-{m:02d}-{d:02d}", False

    fb = (fallback_date or datetime.now(timezone.utc).date().isoformat())[:10]
    return fb, True


def _lookup_catalog(raw_name: str, current_section: str) -> Tuple[str, str, str, bool]:
    low = raw_name.lower()
    for panel, norm_key, canonical_name, aliases in TEST_CATALOG:
        if any(re.search(rf"\b{re.escape(a)}\b", low) for a in aliases):
            return panel, norm_key, canonical_name, True

    slug = re.sub(r"[^a-z0-9]+", "_", low).strip("_") or "unknown_test"
    return current_section or "General Lab", slug, raw_name.strip(" :-"), False


def _parse_value_and_unit(token: str) -> Tuple[Optional[float], str, str]:
    clean = token.strip()
    num_match = re.match(r"^(\d+(?:,\d+)*(?:\.\d+)?)\s*([a-zA-Z%/]+(?:/[a-zA-Z]+)?)?$", clean)
    if num_match:
        val_txt = num_match.group(1)
        return float(val_txt.replace(",", "")), val_txt, normalize_unit(num_match.group(2) or "")
    qual_match = re.search(r"\b(Negative|Positive|Trace|Reactive|Non-Reactive)\b", clean, re.IGNORECASE)
    if qual_match:
        return None, qual_match.group(1), ""
    return None, "", ""


def _is_metadata_line(clean_line: str) -> bool:
    low = clean_line.lower()
    if low.startswith("[unreadable") or set(clean_line) <= set("-=_| "):
        return True
    return any(low.startswith(p) for p in _METADATA_PREFIXES)


def _extract_row_from_line(clean_line: str, current_section: str) -> Optional[Tuple[str, Optional[float], str, str, str, str]]:
    """Parse Markdown table, multi-space columnar, or colon key-value row into (name, val, val_txt, unit, ref, flag)."""
    # 1. Markdown table row: | Test | Result | Unit | Ref Range | Flag |
    if clean_line.startswith("|") and clean_line.endswith("|"):
        cells = [c.strip() for c in clean_line.strip("|").split("|")]
        if len(cells) >= 2:
            if not cells[0] or cells[0].lower() in _TABLE_HEADER_TOKENS or set(cells[0]) <= set("-: "):
                return None
            name = cells[0]
            obs_val, obs_txt, unit = _parse_value_and_unit(cells[1])
            if not obs_txt:
                return None
            ref_range = ""
            printed_flag = ""
            for extra in cells[2:]:
                low_e = extra.lower()
                if not unit and re.match(r"^[a-zA-Z%/]+(?:/[a-zA-Z]+)?$", extra) and low_e not in {"high", "low", "normal", "h", "l", "n"}:
                    unit = normalize_unit(extra)
                elif re.search(r"(\d+(?:\.\d+)?\s*[-–to]+\s*\d+(?:\.\d+)?|<\s*\d+(?:\.\d+)?)", extra):
                    ref_range = extra
                elif low_e in {"h", "high", "l", "low", "n", "normal"}:
                    printed_flag = extra
            return name, obs_val, obs_txt, unit, ref_range, printed_flag

    # 2. Multi-space or tab-separated columnar row
    cols = [c.strip() for c in re.split(r"\s{2,}|\t", clean_line) if c.strip()]
    if len(cols) >= 2:
        name = cols[0].rstrip(":-")
        if not _is_metadata_line(name) and len(name) >= 2:
            obs_val, obs_txt, unit = _parse_value_and_unit(cols[1])
            if obs_txt:
                ref_range = ""
                printed_flag = ""
                for extra in cols[2:]:
                    low_e = extra.lower()
                    if not unit and re.match(r"^[a-zA-Z%/]+(?:/[a-zA-Z]+)?$", extra) and low_e not in {"high", "low", "normal", "h", "l", "n"}:
                        unit = normalize_unit(extra)
                    elif re.search(r"(\d+(?:\.\d+)?\s*[-–to]+\s*\d+(?:\.\d+)?|<\s*\d+(?:\.\d+)?)", extra):
                        ref_m = re.search(r"([<>]?\s*\d+(?:\.\d+)?(?:\s*[-–to]+\s*\d+(?:\.\d+)?)?)", extra)
                        ref_range = ref_m.group(1).strip() if ref_m else extra
                    elif low_e in {"h", "high", "l", "low", "n", "normal"}:
                        printed_flag = extra
                return name, obs_val, obs_txt, unit, ref_range, printed_flag

    # 3. Colon-separated key-value row: Test Name: 14.2 mg/dL (Ref: 10 - 20) [High]
    if ":" in clean_line and not _is_metadata_line(clean_line):
        left, right = clean_line.split(":", 1)
        name = left.strip()
        if 2 <= len(name) <= 60 and not _is_metadata_line(name):
            num_match = re.search(r"(\d+(?:,\d+)*(?:\.\d+)?)\s*([a-zA-Z%/]+(?:/[a-zA-Z]+)?)?", right)
            qual_match = re.search(r"\b(Negative|Positive|Trace|Reactive|Non-Reactive)\b", right, re.IGNORECASE)
            if num_match:
                obs_txt = num_match.group(1)
                obs_val = float(obs_txt.replace(",", ""))
                unit = normalize_unit(num_match.group(2) or "")
            elif qual_match:
                obs_val = None
                obs_txt = qual_match.group(1)
                unit = ""
            else:
                return None

            ref_match = re.search(
                r"(?:reference\s*range|ref\.?\s*range|ref|normal|desirable)\s*[:\-]?\s*([<>]?\s*\d+(?:,\d+)*(?:\.\d+)?(?:\s*[-–to]+\s*\d+(?:,\d+)*(?:\.\d+)?)?)",
                right,
                re.IGNORECASE,
            )
            ref_range = ref_match.group(1).strip() if ref_match else ""
            flag_match = re.search(r"\b(High|Low|Normal)\b|\[(H|L|N)\]", right, re.IGNORECASE)
            printed_flag = (flag_match.group(1) or flag_match.group(2)) if flag_match else ""
            return name, obs_val, obs_txt, unit, ref_range, printed_flag

    return None


def extract_medical_values_from_pages(
    pages: List[Dict[str, Any]],
    fallback_date: Optional[str] = None,
) -> List[ExtractedLabValue]:
    """Extract structured lab values across varied layouts (tables, columns, key-value) including unfamiliar tests."""
    report_date, date_estimated = extract_report_date_from_pages(pages, fallback_date=fallback_date)
    results: List[ExtractedLabValue] = []
    seen = set()
    current_section = "General Lab"

    for page in pages:
        page_num = int(page.get("page_number", 1))
        text = page.get("extracted_text", "") or ""
        for line in text.splitlines():
            clean_line = line.strip()
            if not clean_line or _is_metadata_line(clean_line):
                continue

            # Detect section headings (e.g., LIPID PROFILE, LIVER FUNCTION TEST)
            if (
                len(clean_line) <= 60
                and ":" not in clean_line
                and "|" not in clean_line
                and not re.search(r"\d", clean_line)
                and (clean_line.isupper() or clean_line.istitle())
            ):
                current_section = clean_line.title()
                continue

            parsed = _extract_row_from_line(clean_line, current_section)
            if not parsed:
                continue

            raw_name, obs_val, obs_txt, unit, ref_range, printed_flag = parsed
            panel, norm_key, canonical_name, is_familiar = _lookup_catalog(raw_name, current_section)
            status_flag = _evaluate_against_range(obs_val, ref_range, printed_flag)

            key = (norm_key, page_num)
            if key not in seen:
                seen.add(key)
                results.append(
                    ExtractedLabValue(
                        panel_name=panel,
                        test_name=raw_name,
                        normalized_test_key=norm_key,
                        canonical_test_name=canonical_name,
                        observed_value=obs_val,
                        observed_value_text=obs_txt,
                        unit=unit,
                        reference_range=ref_range,
                        status_flag=status_flag,
                        report_date=report_date,
                        report_date_estimated=date_estimated,
                        page_number=page_num,
                        is_familiar=is_familiar,
                    )
                )
    return results


def inspect_medical_report(pages: List[Dict[str, Any]], fallback_date: Optional[str] = None) -> Dict[str, Any]:
    """Inspect report type, sections, readable findings, missing units/ranges, and unreadable pages."""
    values = extract_medical_values_from_pages(pages, fallback_date=fallback_date)
    unreadable_pages = [
        int(p.get("page_number", 1))
        for p in pages
        if "[UNREADABLE" in (p.get("extracted_text") or "").upper()
    ]
    sections = list(dict.fromkeys(v.panel_name for v in values))
    missing_ranges = [v.test_name for v in values if not v.reference_range]
    missing_units = [v.test_name for v in values if not v.unit and v.observed_value is not None]
    unfamiliar_tests = [v.test_name for v in values if not v.is_familiar]

    combined = " ".join((p.get("extracted_text") or "").lower() for p in pages[:2])
    if any(k in combined for k in ("rx", "tablet", "capsule", "prescription", "dosage")):
        report_type = "prescription"
    elif any(k in combined for k in ("x-ray", "mri", "ct scan", "ultrasound", "radiology", "impression")):
        report_type = "radiology_or_imaging"
    elif any(k in combined for k in ("discharge summary", "admission", "hospital course")):
        report_type = "discharge_summary"
    else:
        report_type = "diagnostic_lab_report"

    return {
        "report_type": report_type,
        "sections": sections,
        "values": to_api_dicts(values),
        "unreadable_pages": unreadable_pages,
        "missing_ranges": missing_ranges,
        "missing_units": missing_units,
        "unfamiliar_tests": unfamiliar_tests,
    }


def to_db_rows(document_id: str, user_id: str, values: List[ExtractedLabValue]) -> List[Dict[str, Any]]:
    return [
        {
            "document_id": document_id,
            "user_id": user_id,
            "panel_name": v.panel_name,
            "test_name": v.test_name or v.canonical_test_name,
            "canonical_test_name": v.normalized_test_key,
            "value_numeric": v.observed_value,
            "value_text": v.observed_value_text,
            "unit": v.unit,
            "reference_range": v.reference_range,
            "status": "unknown" if v.status_flag == "borderline" else v.status_flag,
            "page_number": v.page_number,
            "report_date": v.report_date,
        }
        for v in values
    ]


def to_api_dicts(values: List[ExtractedLabValue]) -> List[Dict[str, Any]]:
    return [asdict(v) for v in values]
