"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import {
  EXPLANATION_STYLES,
  ExplanationStyle,
  LanguageCode,
  SUPPORTED_LANGUAGES,
} from "@/lib/languages";
import { Check, Volume2 } from "lucide-react";

export default function OnboardingPage() {
  const router = useRouter();
  const [language, setLanguage] = useState<LanguageCode>("en");
  const [style, setStyle] = useState<ExplanationStyle>("simple");
  const [autoSpeak, setAutoSpeak] = useState(false);

  function handleContinue() {
    if (typeof window !== "undefined") {
      localStorage.setItem("rv_language", language);
      localStorage.setItem("rv_style", style);
      localStorage.setItem("rv_auto_speak", String(autoSpeak));
    }
    router.push("/chat");
  }

  return (
    <div className="min-h-screen bg-slate-50 py-12 px-4">
      <div className="max-w-2xl mx-auto bg-white rounded-2xl border border-slate-200 shadow-sm p-6 sm:p-10">
        <h1 className="text-2xl sm:text-3xl font-bold text-slate-900">
          Personalize ReportVaani
        </h1>
        <p className="text-slate-600 mt-1">
          Choose your preferred language and how you want medical or legal terms explained. You can
          change this anytime during a chat.
        </p>

        {/* Language Grid */}
        <div className="mt-8">
          <h2 className="text-base font-bold text-slate-900 mb-3">1. Preferred Language</h2>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            {SUPPORTED_LANGUAGES.map((lang) => {
              const selected = language === lang.code;
              return (
                <button
                  key={lang.code}
                  type="button"
                  onClick={() => setLanguage(lang.code)}
                  className={`p-3.5 rounded-xl border text-left transition-all ${
                    selected
                      ? "border-sky-600 bg-sky-50 text-sky-900 ring-2 ring-sky-200"
                      : "border-slate-200 hover:border-slate-300 bg-white"
                  }`}
                >
                  <div className="font-bold text-base">{lang.nativeName}</div>
                  <div className="text-xs text-slate-500 mt-0.5">{lang.nameEn}</div>
                </button>
              );
            })}
          </div>
        </div>

        {/* Explanation Style */}
        <div className="mt-8">
          <h2 className="text-base font-bold text-slate-900 mb-3">2. Explanation Style</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {EXPLANATION_STYLES.map((item) => {
              const selected = style === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setStyle(item.id)}
                  className={`p-4 rounded-xl border text-left transition-all ${
                    selected
                      ? "border-teal-600 bg-teal-50 text-teal-950 ring-2 ring-teal-200"
                      : "border-slate-200 hover:border-slate-300 bg-white"
                  }`}
                >
                  <div className="flex items-center justify-between font-bold">
                    {item.label}
                    {selected && <Check className="w-4 h-4 text-teal-700" />}
                  </div>
                  <div className="text-sm text-slate-600 mt-1">{item.desc}</div>
                </button>
              );
            })}
          </div>
        </div>

        {/* Auto-speak */}
        <div className="mt-8 flex items-center justify-between p-4 rounded-xl bg-slate-50 border border-slate-200">
          <div className="flex items-center gap-3">
            <Volume2 className="w-5 h-5 text-sky-700" />
            <div>
              <div className="font-semibold text-slate-900">Auto-Speak Responses</div>
              <div className="text-sm text-slate-600">Automatically read AI answers aloud</div>
            </div>
          </div>
          <input
            type="checkbox"
            checked={autoSpeak}
            onChange={(e) => setAutoSpeak(e.target.checked)}
            className="w-5 h-5 accent-sky-600"
            aria-label="Auto-Speak Responses"
          />
        </div>

        <button
          type="button"
          onClick={handleContinue}
          className="mt-8 w-full rounded-xl bg-sky-600 hover:bg-sky-700 text-white py-3.5 text-base font-semibold shadow-sm transition-colors"
        >
          Continue to ReportVaani Chat →
        </button>
      </div>
    </div>
  );
}
