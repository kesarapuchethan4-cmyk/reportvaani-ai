"use client";

import { useState } from "react";
import Link from "next/link";
import { LanguageCode } from "@/lib/languages";
import { useVoiceAssistant } from "@/hooks/useVoiceAssistant";
import {
  Calendar,
  ChevronDown,
  ChevronUp,
  MessageSquare,
  Scale,
  Square,
  Users,
  Volume2,
} from "lucide-react";

export interface LegalAnalysisData {
  document_type: string;
  parties: { role: string; name: string; party: string; page_number: number; citation: string }[];
  dates_deadlines: { date: string; context: string; page_number: number; citation: string }[];
  obligations: {
    obligation: string;
    financial_terms?: string[];
    page_number: number;
    citation: string;
  }[];
  clauses: {
    section_or_clause: string;
    clause_text: string;
    plain_explanation: string;
    page_number: number;
    citation: string;
  }[];
  glossary: { term: string; explanation: string }[];
  disclaimer: string;
}

export function LegalAnalysisPanel({
  documentId,
  analysis,
  language = "en",
  onSelectPage,
}: {
  documentId: string;
  analysis: LegalAnalysisData;
  language?: LanguageCode;
  onSelectPage?: (page: number) => void;
}) {
  const [openClauseIdx, setOpenClauseIdx] = useState<number | null>(0);
  const voice = useVoiceAssistant({ language, onTranscript: () => {} });

  const voiceSummary = [
    analysis.disclaimer,
    ...analysis.parties.map((p) => p.party),
    ...analysis.clauses.slice(0, 3).map((c) => c.plain_explanation),
  ].join(". ");

  return (
    <div className="space-y-4">
      {/* Legal Disclaimer Banner */}
      <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-300 text-amber-950 text-xs flex items-start justify-between gap-2">
        <div className="flex items-start gap-2">
          <Scale className="w-4 h-4 shrink-0 mt-0.5 text-amber-700" />
          <span>{analysis.disclaimer}</span>
        </div>
        <button
          type="button"
          onClick={() => void voice.speakText("legal-summary", voiceSummary)}
          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white border border-amber-300 font-semibold shrink-0"
        >
          {voice.isSpeaking ? (
            <>
              <Square className="w-3 h-3 text-red-600" /> Stop
            </>
          ) : (
            <>
              <Volume2 className="w-3 h-3" /> Listen
            </>
          )}
        </button>
      </div>

      {/* Parties & Roles */}
      {analysis.parties.length > 0 && (
        <div className="p-4 rounded-xl bg-white border border-slate-200 space-y-2">
          <div className="flex items-center gap-2 font-bold text-slate-900 text-sm">
            <Users className="w-4 h-4 text-sky-700" /> Parties &amp; Roles
          </div>
          <div className="flex flex-wrap gap-2">
            {analysis.parties.map((p, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => onSelectPage?.(p.page_number)}
                className="px-3 py-1 rounded-lg bg-slate-50 hover:bg-sky-50 border border-slate-200 text-xs font-semibold text-slate-800"
              >
                {p.party} <span className="text-sky-700">{p.citation}</span>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Deadlines & Dates */}
      {analysis.dates_deadlines.length > 0 && (
        <div className="p-4 rounded-xl bg-white border border-slate-200 space-y-2">
          <div className="flex items-center gap-2 font-bold text-slate-900 text-sm">
            <Calendar className="w-4 h-4 text-teal-700" /> Important Dates &amp; Deadlines
          </div>
          <ul className="space-y-1.5 text-xs text-slate-700">
            {analysis.dates_deadlines.map((d, idx) => (
              <li key={idx} className="flex items-start justify-between gap-2">
                <span>
                  <strong className="text-slate-900">{d.date}:</strong> {d.context}
                </span>
                <button
                  type="button"
                  onClick={() => onSelectPage?.(d.page_number)}
                  className="text-sky-700 font-semibold shrink-0"
                >
                  {d.citation}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Clauses Accordion */}
      {analysis.clauses.length > 0 && (
        <div className="rounded-xl bg-white border border-slate-200 divide-y divide-slate-100">
          <div className="px-4 py-3 font-bold text-slate-900 text-sm">
            Plain-Language Clauses &amp; Obligations
          </div>
          {analysis.clauses.map((c, idx) => {
            const isOpen = openClauseIdx === idx;
            return (
              <div key={idx} className="p-3.5">
                <button
                  type="button"
                  onClick={() => setOpenClauseIdx(isOpen ? null : idx)}
                  className="w-full flex items-center justify-between text-left text-sm font-semibold text-slate-900"
                >
                  <span>
                    {c.section_or_clause} <span className="text-xs text-sky-700">{c.citation}</span>
                  </span>
                  {isOpen ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
                </button>
                {isOpen && (
                  <div className="mt-2 space-y-2 text-xs">
                    <p className="text-slate-700 bg-slate-50 p-2.5 rounded-lg border border-slate-200">
                      {c.clause_text}
                    </p>
                    <p className="text-slate-800 font-medium">{c.plain_explanation}</p>
                    <div className="flex items-center gap-3">
                      <button
                        type="button"
                        onClick={() => onSelectPage?.(c.page_number)}
                        className="text-sky-700 font-semibold hover:underline"
                      >
                        Jump to {c.citation}
                      </button>
                      <Link
                        href={`/chat?doc=${documentId}&prompt=${encodeURIComponent(
                          `Explain ${c.section_or_clause} from ${c.citation}: ${c.clause_text}`
                        )}`}
                        className="inline-flex items-center gap-1 text-teal-700 font-semibold hover:underline"
                      >
                        <MessageSquare className="w-3.5 h-3.5" /> Ask AI About This Clause
                      </Link>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {/* Glossary */}
      {analysis.glossary.length > 0 && (
        <div className="p-4 rounded-xl bg-white border border-slate-200 space-y-2">
          <div className="font-bold text-slate-900 text-sm">Legal Terms Explained</div>
          <div className="space-y-1.5">
            {analysis.glossary.map((g) => (
              <div key={g.term} className="text-xs text-slate-700">
                <span className="inline-block font-bold text-slate-900 bg-slate-100 px-2 py-0.5 rounded mr-1.5">
                  {g.term}
                </span>
                {g.explanation}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
