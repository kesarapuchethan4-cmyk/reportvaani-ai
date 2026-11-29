from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class LanguageConfig:
    code: str
    name_en: str
    native_name: str
    speech_locale: str
    script_name: str


SUPPORTED_LANGUAGES: Dict[str, LanguageConfig] = {
    "te": LanguageConfig(code="te", name_en="Telugu", native_name="తెలుగు", speech_locale="te-IN", script_name="Telugu script"),
    "hi": LanguageConfig(code="hi", name_en="Hindi", native_name="हिन्दी", speech_locale="hi-IN", script_name="Devanagari script"),
    "en": LanguageConfig(code="en", name_en="English", native_name="English", speech_locale="en-IN", script_name="English"),
    "ta": LanguageConfig(code="ta", name_en="Tamil", native_name="தமிழ்", speech_locale="ta-IN", script_name="Tamil script"),
    "kn": LanguageConfig(code="kn", name_en="Kannada", native_name="ಕನ್ನಡ", speech_locale="kn-IN", script_name="Kannada script"),
    "ml": LanguageConfig(code="ml", name_en="Malayalam", native_name="മലയാളം", speech_locale="ml-IN", script_name="Malayalam script"),
    "mr": LanguageConfig(code="mr", name_en="Marathi", native_name="मराठी", speech_locale="mr-IN", script_name="Devanagari script"),
    "bn": LanguageConfig(code="bn", name_en="Bengali", native_name="বাংলা", speech_locale="bn-IN", script_name="Bengali script"),
    "gu": LanguageConfig(code="gu", name_en="Gujarati", native_name="ગુજરાતી", speech_locale="gu-IN", script_name="Gujarati script"),
}

EXPLANATION_STYLES: List[str] = ["simple", "beginner", "detailed", "technical"]


def normalize_language_code(value: str) -> str:
    """Resolve short code, locale (e.g. te-IN), or display label to canonical 2-letter code."""
    raw = (value or "en").strip().lower()
    if raw in SUPPORTED_LANGUAGES:
        return raw
    short = raw.split("-", 1)[0]
    if short in SUPPORTED_LANGUAGES:
        return short
    for code, cfg in SUPPORTED_LANGUAGES.items():
        if cfg.name_en.lower() in raw or cfg.native_name.lower() in raw:
            return code
    return "en"


def get_language_config(code: str) -> LanguageConfig:
    return SUPPORTED_LANGUAGES.get(normalize_language_code(code), SUPPORTED_LANGUAGES["en"])
