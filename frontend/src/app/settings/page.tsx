"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  EXPLANATION_STYLES,
  ExplanationStyle,
  LanguageCode,
  SUPPORTED_LANGUAGES,
} from "@/lib/languages";
import { ArrowLeft, CheckCircle2 } from "lucide-react";

export default function SettingsPage() {
  const [language, setLanguage] = useState<LanguageCode>("en");
  const [style, setStyle] = useState<ExplanationStyle>("simple");
  const [autoSpeak, setAutoSpeak] = useState(false);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    if (typeof window !== "undefined") {
      setLanguage((localStorage.getItem("rv_language") as LanguageCode) || "en");
      setStyle((localStorage.getItem("rv_style") as ExplanationStyle) || "simple");
      setAutoSpeak(localStorage.getItem("rv_auto_speak") === "true");
    }
  }, []);

  function savePreferences() {
    if (typeof window !== "undefined") {
      localStorage.setItem("rv_language", language);
      localStorage.setItem("rv_style", style);
      localStorage.setItem("rv_auto_speak", String(autoSpeak));
      setSaved(true);
      setTimeout(() => setSaved(false), 2500);
    }
  }

  return (
    <div className="min-h-screen bg-slate-50 py-10 px-4">
      <div className="max-w-2xl mx-auto bg-white rounded-2xl border border-slate-200 p-6 sm:p-8 space-y-6">
        <div className="flex items-center justify-between">
          <Link href="/chat" className="inline-flex items-center gap-1.5 text-sm text-slate-600 hover:text-slate-900">
            <ArrowLeft className="w-4 h-4" /> Back to Chat
          </Link>
          <Link href="/profile" className="text-sm font-semibold text-sky-700 hover:underline">
            Profile →
          </Link>
        </div>

        <h1 className="text-2xl font-bold text-slate-900">Settings</h1>

        <div>
          <label className="block text-sm font-bold text-slate-800 mb-2">Default Language</label>
          <select
            value={language}
            onChange={(e) => setLanguage(e.target.value as LanguageCode)}
            className="w-full rounded-xl border border-slate-300 px-4 py-2.5 text-base"
          >
            {SUPPORTED_LANGUAGES.map((l) => (
              <option key={l.code} value={l.code}>
                {l.nativeName} ({l.nameEn})
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-sm font-bold text-slate-800 mb-2">Explanation Style</label>
          <select
            value={style}
            onChange={(e) => setStyle(e.target.value as ExplanationStyle)}
            className="w-full rounded-xl border border-slate-300 px-4 py-2.5 text-base"
          >
            {EXPLANATION_STYLES.map((s) => (
              <option key={s.id} value={s.id}>
                {s.label} — {s.desc}
              </option>
            ))}
          </select>
        </div>

        <label className="flex items-center justify-between p-4 rounded-xl bg-slate-50 border border-slate-200 cursor-pointer">
          <span className="font-semibold text-slate-800">Auto-Speak AI Responses</span>
          <input
            type="checkbox"
            checked={autoSpeak}
            onChange={(e) => setAutoSpeak(e.target.checked)}
            className="w-5 h-5 accent-sky-600"
          />
        </label>

        <button
          type="button"
          onClick={savePreferences}
          className="w-full rounded-xl bg-sky-600 hover:bg-sky-700 text-white py-3 font-semibold"
        >
          Save Preferences
        </button>

        {saved && (
          <div className="flex items-center gap-2 text-emerald-700 text-sm font-semibold">
            <CheckCircle2 className="w-4 h-4" /> Preferences saved.
          </div>
        )}
      </div>
    </div>
  );
}
