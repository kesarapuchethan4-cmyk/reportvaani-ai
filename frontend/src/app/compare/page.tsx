"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { API_BASE_URL, getValidAccessToken } from "@/lib/auth";
import {
  EXPLANATION_STYLES,
  ExplanationStyle,
  LanguageCode,
  SUPPORTED_LANGUAGES,
} from "@/lib/languages";
import { useVoiceAssistant } from "@/hooks/useVoiceAssistant";
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceArea,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertTriangle, ArrowLeft, Square, TrendingUp, Volume2 } from "lucide-react";

interface DocItem {
  id: string;
  title: string;
  document_category: string;
  created_at: string;
}

interface ComparisonSeriesPoint {
  document_id: string;
  title: string;
  report_date: string;
  observed_value: number | null;
  observed_value_text: string;
  unit: string;
  reference_range: string;
  status_flag: string;
  page_number: number;
}

interface ComparisonItem {
  normalized_test_key: string;
  test_name: string;
  panel_name: string;
  unit: string;
  unit_mismatch: boolean;
  unit_compatible: boolean;
  reference_range: string;
  ref_low: number | null;
  ref_high: number | null;
  previous_value: string | null;
  current_value: string;
  delta: number | null;
  percent_change: number | null;
  trend: string;
  cited_pages: { document_id: string; page_number: number }[];
  series: ComparisonSeriesPoint[];
}

export default function CompareReportsPage() {
  const [docs, setDocs] = useState<DocItem[]>([]);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [language, setLanguage] = useState<LanguageCode>("en");
  const [style, setStyle] = useState<ExplanationStyle>("simple");
  const [comparisons, setComparisons] = useState<ComparisonItem[]>([]);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [summary, setSummary] = useState<string>("");
  const [disclaimer, setDisclaimer] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const voice = useVoiceAssistant({
    language,
    onTranscript: () => {},
  });

  useEffect(() => {
    async function loadDocs() {
      const token = await getValidAccessToken();
      if (!token) return;
      const res = await fetch(`${API_BASE_URL}/api/v1/documents`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) {
        const data = await res.json();
        setDocs(data.documents ?? []);
      }
    }
    void loadDocs();
  }, []);

  function toggleDoc(id: string) {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  }

  async function runComparison() {
    setError(null);
    if (selectedIds.length < 2) {
      setError("Please select at least 2 dated reports to compare.");
      return;
    }
    const token = await getValidAccessToken();
    if (!token) {
      setError("Please sign in to compare your reports.");
      return;
    }

    setLoading(true);
    try {
      const res = await fetch(`${API_BASE_URL}/api/v1/medical/compare`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          document_ids: selectedIds,
          language_code: language,
          explanation_style: style,
        }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || `Comparison failed (${res.status})`);
      }
      const data = await res.json();
      setComparisons(data.comparisons ?? []);
      setWarnings(data.warnings ?? []);
      setSummary(data.summary ?? "");
      setDisclaimer(data.disclaimer ?? "");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Comparison failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="bg-white border-b border-slate-200 px-4 sm:px-8 py-4">
        <div className="max-w-6xl mx-auto flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <Link
              href="/chat"
              className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900"
            >
              <ArrowLeft className="w-4 h-4" /> Back to Chat
            </Link>
            <span className="text-slate-300">|</span>
            <h1 className="text-xl font-bold text-slate-900">Medical Report Comparison</h1>
          </div>

          <div className="flex items-center gap-2">
            <select
              aria-label="Summary Language"
              value={language}
              onChange={(e) => setLanguage(e.target.value as LanguageCode)}
              className="rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-sm font-semibold"
            >
              {SUPPORTED_LANGUAGES.map((l) => (
                <option key={l.code} value={l.code}>
                  {l.nativeName} ({l.nameEn})
                </option>
              ))}
            </select>
            <select
              aria-label="Summary Style"
              value={style}
              onChange={(e) => setStyle(e.target.value as ExplanationStyle)}
              className="rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-sm font-semibold"
            >
              {EXPLANATION_STYLES.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.label}
                </option>
              ))}
            </select>
          </div>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-4 sm:px-8 py-8 space-y-8">
        <section className="bg-white rounded-2xl border border-slate-200 p-6">
          <h2 className="text-lg font-bold text-slate-900">Select 2 or more reports to compare</h2>
          <p className="text-sm text-slate-600 mt-1">
            ReportVaani validates unit compatibility (e.g., mg/dL vs mmol/L) before computing deltas or plotting trends.
          </p>

          {docs.length === 0 ? (
            <p className="mt-4 text-slate-500 text-sm">
              No uploaded documents found.{" "}
              <Link href="/documents" className="text-sky-700 underline">
                Upload your lab reports first
              </Link>
              .
            </p>
          ) : (
            <div className="mt-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
              {docs.map((d) => {
                const checked = selectedIds.includes(d.id);
                return (
                  <button
                    key={d.id}
                    type="button"
                    onClick={() => toggleDoc(d.id)}
                    className={`p-3.5 rounded-xl border text-left transition-all ${
                      checked
                        ? "border-sky-600 bg-sky-50 ring-2 ring-sky-200"
                        : "border-slate-200 hover:border-slate-300"
                    }`}
                  >
                    <div className="font-semibold text-slate-900 truncate">{d.title}</div>
                    <div className="text-xs text-slate-500 mt-1">
                      {new Date(d.created_at).toLocaleDateString()} • {d.document_category}
                    </div>
                  </button>
                );
              })}
            </div>
          )}

          {error && (
            <div className="mt-4 p-3 rounded-xl bg-red-50 border border-red-200 text-red-800 text-sm">
              {error}
            </div>
          )}

          <button
            type="button"
            disabled={loading || selectedIds.length < 2}
            onClick={() => void runComparison()}
            className="mt-5 inline-flex items-center gap-2 rounded-xl bg-sky-600 hover:bg-sky-700 disabled:opacity-50 text-white px-5 py-2.5 text-sm font-semibold"
          >
            <TrendingUp className="w-4 h-4" />
            {loading ? "Comparing..." : "Compare Selected Reports"}
          </button>
        </section>

        {summary && (
          <section className="bg-white rounded-2xl border border-sky-200 p-6 space-y-3 shadow-xs">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-lg font-bold text-slate-900">Multilingual Summary</h2>
              <button
                type="button"
                onClick={() => void voice.speakText("compare-summary", summary)}
                className="inline-flex items-center gap-1.5 rounded-xl bg-sky-50 hover:bg-sky-100 border border-sky-200 px-3.5 py-1.5 text-sm font-semibold text-sky-900"
              >
                {voice.isSpeaking ? (
                  <>
                    <Square className="w-4 h-4 text-red-600" /> Stop
                  </>
                ) : (
                  <>
                    <Volume2 className="w-4 h-4" /> Listen
                  </>
                )}
              </button>
            </div>
            <p className="text-base text-slate-800 leading-relaxed">{summary}</p>
          </section>
        )}

        {warnings.length > 0 && (
          <div className="p-4 rounded-2xl bg-amber-50 border border-amber-300 text-amber-950 space-y-1">
            <div className="flex items-center gap-2 font-bold">
              <AlertTriangle className="w-5 h-5 text-amber-700" />
              Unit Compatibility Warning
            </div>
            {warnings.map((w) => (
              <p key={w} className="text-sm">
                {w}
              </p>
            ))}
          </div>
        )}

        {comparisons.length > 0 && (
          <section className="bg-white rounded-2xl border border-slate-200 p-6 overflow-x-auto">
            <h2 className="text-lg font-bold text-slate-900 mb-4">Side-by-Side Comparison Table</h2>
            <table className="w-full text-sm text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-4">Test Name</th>
                  <th className="py-2 pr-4">Previous Value</th>
                  <th className="py-2 pr-4">Current Value</th>
                  <th className="py-2 pr-4">Unit</th>
                  <th className="py-2 pr-4">Reference Range</th>
                  <th className="py-2 pr-4">Change (Δ / %)</th>
                  <th className="py-2">Citations</th>
                </tr>
              </thead>
              <tbody>
                {comparisons.map((c) => (
                  <tr key={c.normalized_test_key} className="border-b border-slate-100">
                    <td className="py-2.5 pr-4 font-semibold text-slate-900">{c.test_name}</td>
                    <td className="py-2.5 pr-4">{c.previous_value ?? "—"}</td>
                    <td className="py-2.5 pr-4 font-bold">{c.current_value}</td>
                    <td className="py-2.5 pr-4">{c.unit || "—"}</td>
                    <td className="py-2.5 pr-4 text-slate-600">{c.reference_range || "Not printed"}</td>
                    <td className="py-2.5 pr-4 font-semibold">
                      {c.unit_mismatch ? (
                        <span className="text-amber-800 bg-amber-50 px-2 py-0.5 rounded border border-amber-200 text-xs">
                          Blocked (Unit Mismatch)
                        </span>
                      ) : c.delta !== null ? (
                        <span>
                          {c.delta > 0 ? "+" : ""}
                          {c.delta}
                          {c.percent_change !== null && ` (${c.percent_change > 0 ? "+" : ""}${c.percent_change}%)`}
                        </span>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className="py-2.5">
                      <div className="flex flex-wrap gap-1">
                        {c.cited_pages.map((cp, idx) => (
                          <Link
                            key={`${cp.document_id}-${idx}`}
                            href={`/documents/${cp.document_id}`}
                            className="text-xs font-semibold text-sky-700 bg-sky-50 px-2 py-0.5 rounded border border-sky-200"
                          >
                            [Page {cp.page_number}]
                          </Link>
                        ))}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        )}

        {comparisons.some((c) => c.unit_compatible && c.series.length >= 2) && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {comparisons
              .filter((c) => c.unit_compatible && c.series.length >= 2)
              .map((comp) => (
                <section
                  key={`chart-${comp.normalized_test_key}`}
                  className="bg-white rounded-2xl border border-slate-200 p-6 space-y-3"
                >
                  <div className="flex items-center justify-between">
                    <h3 className="font-bold text-slate-900">
                      {comp.test_name} ({comp.unit})
                    </h3>
                    {comp.reference_range && (
                      <span className="text-xs text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded border border-emerald-200">
                        Ref: {comp.reference_range}
                      </span>
                    )}
                  </div>
                  <div className="h-56 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={comp.series}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis dataKey="report_date" tick={{ fontSize: 12 }} />
                        <YAxis tick={{ fontSize: 12 }} />
                        <Tooltip />
                        {comp.ref_low !== null && comp.ref_high !== null && (
                          <ReferenceArea
                            y1={comp.ref_low}
                            y2={comp.ref_high}
                            fill="#10b981"
                            fillOpacity={0.12}
                          />
                        )}
                        <Line
                          type="monotone"
                          dataKey="observed_value"
                          stroke="#0284c7"
                          strokeWidth={3}
                          dot={{ r: 5 }}
                        />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                </section>
              ))}
          </div>
        )}

        {disclaimer && (
          <p className="text-sm text-slate-600 bg-sky-50 border border-sky-200 rounded-xl p-4">
            {disclaimer}
          </p>
        )}
      </main>
    </div>
  );
}
