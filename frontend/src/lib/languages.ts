export type LanguageCode = "te" | "hi" | "en" | "ta" | "kn" | "ml" | "mr" | "bn" | "gu";
export type ExplanationStyle = "simple" | "beginner" | "detailed" | "technical";

export interface LanguageOption {
  code: LanguageCode;
  nameEn: string;
  nativeName: string;
  speechLocale: string;
}

export const SUPPORTED_LANGUAGES: LanguageOption[] = [
  { code: "en", nameEn: "English", nativeName: "English", speechLocale: "en-IN" },
  { code: "te", nameEn: "Telugu", nativeName: "తెలుగు", speechLocale: "te-IN" },
  { code: "hi", nameEn: "Hindi", nativeName: "हिन्दी", speechLocale: "hi-IN" },
  { code: "ta", nameEn: "Tamil", nativeName: "தமிழ்", speechLocale: "ta-IN" },
  { code: "kn", nameEn: "Kannada", nativeName: "ಕನ್ನಡ", speechLocale: "kn-IN" },
  { code: "ml", nameEn: "Malayalam", nativeName: "മലയാളം", speechLocale: "ml-IN" },
  { code: "mr", nameEn: "Marathi", nativeName: "मराठी", speechLocale: "mr-IN" },
  { code: "bn", nameEn: "Bengali", nativeName: "বাংলা", speechLocale: "bn-IN" },
  { code: "gu", nameEn: "Gujarati", nativeName: "ગુજરાતી", speechLocale: "gu-IN" },
];

export const EXPLANATION_STYLES: { id: ExplanationStyle; label: string; desc: string }[] = [
  { id: "simple", label: "Simple", desc: "Everyday words, short sentences, senior-friendly" },
  { id: "beginner", label: "Beginner", desc: "Gentle explanations with helpful context" },
  { id: "detailed", label: "Detailed", desc: "Thorough breakdown with medical/legal terms explained" },
  { id: "technical", label: "Technical", desc: "Clinical & legal terminology preserved in full" },
];

export function getLanguageOption(code: string): LanguageOption {
  return SUPPORTED_LANGUAGES.find((l) => l.code === code) ?? SUPPORTED_LANGUAGES[0];
}
