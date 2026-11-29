import re
from typing import Any, Dict, List

LEGAL_DISCLAIMERS: Dict[str, str] = {
    "en": "Disclaimer: ReportVaani provides informational explanations only and does not replace a qualified advocate or provide formal legal advice.",
    "te": "గమనిక: ReportVaani కేవలం అవగాహన కోసం మాత్రమే సమాచారాన్ని అందిస్తుంది. ఇది అర్హత కలిగిన న్యాయవాది సలహాకు ప్రత్యామ్నాయం కాదు.",
    "hi": "अस्वीकरण: ReportVaani केवल जानकारी और समझने के लिए है। यह किसी योग्य वकील की कानूनी सलाह का विकल्प नहीं है।",
    "ta": "பொறுப்புத் துறப்பு: ReportVaani தகவல் புரிதலுக்காக மட்டுமே; இது தகுதியான வழக்கறிஞரின் சட்ட ஆலோசனைக்கு மாற்றாகாது.",
    "kn": "ಹಕ್ಕುತ್ಯಾಗ: ReportVaani ಕೇವಲ ಮಾಹಿತಿಗಾಗಿ ಮಾತ್ರ; ಇದು ಅರ್ಹ ವಕೀಲರ ಕಾನೂನು ಸಲಹೆಗೆ ಪರ್ಯಾಯವಲ್ಲ.",
    "ml": "അറിയിപ്പ്: ReportVaani വിവരങ്ങൾ മനസ്സിലാക്കാൻ മാത്രമാണ്; ഇത് യോഗ്യതയുള്ള അഭിഭാഷകന്റെ നിയമോപദേശത്തിന് പകരമല്ല.",
    "mr": "अस्वीकरण: ReportVaani फक्त माहिती समजून घेण्यासाठी आहे; ते पात्र वकिलाच्या कायदेशीर सल्ल्याला पर्याय नाही.",
    "bn": "দাবিত্যাগ: ReportVaani শুধুমাত্র তথ্য বোঝার জন্য; এটি কোনো যোগ্য আইনজীবীর পরামর্শের বিকল্প নয়।",
    "gu": "અસ્વીકરણ: ReportVaani માત્ર માહિતી સમજવા માટે છે; તે કોઈ યોગ્ય વકીલની કાનૂની સલાહનો વિકલ્પ નથી.",
}

LEGAL_DISCLAIMER = LEGAL_DISCLAIMERS["en"]

GLOSSARY_TERMS: List[Dict[str, Any]] = [
    {
        "term": "Indemnity",
        "explanations": {
            "en": "A promise to compensate the other party if a specific loss or damage happens.",
            "te": "Indemnity: ఏదైనా నష్టం జరిగితే ఒక పక్షం మరొక పక్షానికి నష్టపరిహారం చెల్లించే బాధ్యత.",
            "hi": "Indemnity: किसी नुकसान या क्षति की भरपाई करने की जिम्मेदारी।",
        },
    },
    {
        "term": "Notice Period",
        "explanations": {
            "en": "Advance written warning time required before ending the agreement or vacating.",
            "te": "Notice Period: ఒప్పందాన్ని రద్దు చేసే ముందు లేదా ఇల్లు ఖాళీ చేసే ముందు ముందస్తుగా ఇవ్వాల్సిన గడువు.",
            "hi": "Notice Period: समझौता समाप्त करने या खाली करने से पहले दी जाने वाली पूर्व सूचना की अवधि।",
        },
    },
    {
        "term": "Lock-in Period",
        "explanations": {
            "en": "Minimum duration during which neither party can cancel the agreement without penalty.",
            "te": "Lock-in Period: జరిమానా లేకుండా ఒప్పందాన్ని రద్దు చేయలేని కనీస కాలపరిమిति.",
            "hi": "Lock-in Period: वह न्यूनतम समय जिसमें बिना जुर्माने के समझौता समाप्त नहीं किया जा सकता।",
        },
    },
    {
        "term": "Security Deposit",
        "explanations": {
            "en": "Refundable money held to cover unpaid dues or property damage.",
            "te": "Security Deposit: బకాయిలు లేదా నష్టం జరిగితే సర్దుబాటు చేయడానికి ఉంచే తిరిగి చెల్లించదగిన మొత్తం.",
            "hi": "Security Deposit: बकाया या नुकसान की भरपाई के लिए रखी गई वापसी योग्य राशि।",
        },
    },
    {
        "term": "Jurisdiction",
        "explanations": {
            "en": "The specific city or court empowered to hear disputes under this document.",
            "te": "Jurisdiction: ఈ ఒప్పందానికి సంబంధించిన వివాదాలను విచారించే అధికార పరిధి గల కోర్టు.",
            "hi": "Jurisdiction: विवाद होने पर सुनवाई करने का अधिकार रखने वाला न्यायालय या क्षेत्र।",
        },
    },
]


def classify_legal_document_type(text: str) -> str:
    low = text.lower()
    if any(k in low for k in ("landlord", "tenant", "lessor", "lessee", "rental agreement", "lease")):
        return "rental_agreement"
    if any(k in low for k in ("legal notice", "advocate", "cease and desist", "demand notice")):
        return "legal_notice"
    if any(k in low for k in ("employment", "service agreement", "salary", "probation", "non-compete")):
        return "employment_or_service_contract"
    if any(k in low for k in ("court", "petitioner", "respondent", "hon'ble", "order")):
        return "court_order"
    if any(k in low for k in ("government", "ministry", "department", "memo", "circular")):
        return "government_letter"
    return "general_legal"


def analyze_legal_pages(
    pages: List[Dict[str, Any]],
    language_code: str = "en",
    explanation_style: str = "simple",
) -> Dict[str, Any]:
    """Extract document type, parties, dates/deadlines, obligations, clauses, glossary, and disclaimer."""
    full_text = "\n".join((p.get("extracted_text") or "") for p in pages)
    doc_type = classify_legal_document_type(full_text)
    disclaimer = LEGAL_DISCLAIMERS.get(language_code, LEGAL_DISCLAIMER)

    parties: List[Dict[str, Any]] = []
    dates_deadlines: List[Dict[str, Any]] = []
    obligations: List[Dict[str, Any]] = []
    clauses: List[Dict[str, Any]] = []

    date_pattern = re.compile(
        r"\b(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2}|\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{2,4})\b",
        re.IGNORECASE,
    )
    party_pattern = re.compile(
        r"\b(Landlord|Tenant|Lessor|Lessee|Employer|Employee|Sender|Recipient|Petitioner|Respondent)\b\s*[:\-]\s*([A-Za-z .]{2,50})",
        re.IGNORECASE,
    )
    money_pattern = re.compile(r"(?:Rs\.?|INR|₹)\s*[\d,]+(?:\.\d+)?", re.IGNORECASE)
    obligation_kws = ("shall", "must", "agrees to", "required to", "liable", "notice period", "penalty", "deposit", "within")

    for page in pages:
        page_num = int(page.get("page_number", 1))
        text = page.get("extracted_text", "") or ""
        for line in text.splitlines():
            clean = line.strip()
            if not clean:
                continue

            for m in party_pattern.finditer(clean):
                parties.append(
                    {
                        "role": m.group(1).title(),
                        "name": m.group(2).strip(" ,.;"),
                        "party": f"{m.group(1).title()}: {m.group(2).strip(' ,.;')}",
                        "page_number": page_num,
                        "citation": f"[Page {page_num}]",
                    }
                )

            for dm in date_pattern.finditer(clean):
                dates_deadlines.append(
                    {
                        "date": dm.group(0),
                        "context": clean[:180],
                        "page_number": page_num,
                        "citation": f"[Page {page_num}]",
                    }
                )

            low = clean.lower()
            if any(kw in low for kw in obligation_kws):
                amounts = money_pattern.findall(clean)
                obligations.append(
                    {
                        "obligation": clean[:240],
                        "financial_terms": amounts,
                        "page_number": page_num,
                        "citation": f"[Page {page_num}]",
                    }
                )

            sec_match = re.match(r"^(Clause\s+\d+|Section\s+\d+|Article\s+\d+|\d+\.)\s*(.*)", clean, re.IGNORECASE)
            if sec_match:
                clauses.append(
                    {
                        "section_or_clause": sec_match.group(1).strip(),
                        "clause_text": clean[:260],
                        "plain_explanation": f"Plain summary ({explanation_style}): {sec_match.group(2)[:180].strip()}",
                        "page_number": page_num,
                        "citation": f"[Page {page_num}]",
                    }
                )

    low_full = full_text.lower()
    glossary = []
    for item in GLOSSARY_TERMS:
        if item["term"].lower() in low_full:
            exp = item["explanations"].get(language_code) or item["explanations"]["en"]
            glossary.append({"term": item["term"], "explanation": exp})

    return {
        "document_type": doc_type,
        "parties": parties[:12],
        "dates_deadlines": dates_deadlines[:15],
        "obligations": obligations[:15],
        "clauses": clauses[:15],
        "glossary": glossary,
        "disclaimer": disclaimer,
    }
