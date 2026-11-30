"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import { API_BASE_URL, getValidAccessToken } from "@/lib/auth";
import { EXPLANATION_STYLES, ExplanationStyle } from "@/lib/languages";
import { LabResultsTable, LabValueItem } from "@/components/medical/LabResultsTable";
import { LegalAnalysisData, LegalAnalysisPanel } from "@/components/legal/LegalAnalysisPanel";
import {
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
  FileText,
  MessageSquare,
} from "lucide-react";

interface DocPage {
  page_number: number;
  extracted_text: string;
  ocr_used: boolean;
  extraction_method: string;
}

interface DocDetail {
  document: {
    id: string;
    title: string;
    filename: string;
    file_type: string;
    document_category: string;
    page_count: number;
    status: string;
  };
  signed_url: string | null;
  pages: DocPage[];
}

export default function DocumentViewerPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const [detail, setDetail] = useState<DocDetail | null>(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [viewMode, setViewMode] = useState<"preview" | "text">("text");
  const [style, setStyle] = useState<ExplanationStyle>("simple");
  const [labValues, setLabValues] = useState<LabValueItem[]>([]);
  const [legalAnalysis, setLegalAnalysis] = useState<LegalAnalysisData | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function load() {
      const token = await getValidAccessToken();
      if (!token) {
        setError("Please sign in to view this document.");
        return;
      }
      const res = await fetch(`${API_BASE_URL}/api/v1/documents/${params.id}`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!res.ok) {
        setError(`Could not load document (HTTP ${res.status}).`);
        return;
      }
      const data: DocDetail = await res.json();
      if (data.signed_url && data.signed_url.startsWith("/api/")) {
        const fileRes = await fetch(`${API_BASE_URL}${data.signed_url}`, {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (fileRes.ok) {
          const blob = await fileRes.blob();
          data.signed_url = URL.createObjectURL(blob);
        } else {
          data.signed_url = null;
        }
      }
      setDetail(data);
      if (data.signed_url) setViewMode("preview");

      if (data.document.document_category === "medical") {
        const medRes = await fetch(`${API_BASE_URL}/api/v1/medical/documents/${params.id}/values`, {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (medRes.ok) {
          const medData = await medRes.json();
          setLabValues(medData.values ?? []);
        }
      } else if (data.document.document_category === "legal") {
        const legRes = await fetch(`${API_BASE_URL}/api/v1/legal/documents/${params.id}/analyze`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${token}`,
          },
          body: JSON.stringify({ language_code: "en", explanation_style: "simple" }),
        });
        if (legRes.ok) {
          const legData = await legRes.json();
          setLegalAnalysis(legData);
        }
      }
    }
    void load();
  }, [params.id]);

  if (error) {
    return (
      <div className="min-h-screen bg-slate-50 p-8">
        <Link href="/documents" className="text-sky-700 underline text-sm">
          ← Back to My Documents
        </Link>
        <div className="mt-4 p-4 rounded-xl bg-red-50 border border-red-200 text-red-800">
          {error}
        </div>
      </div>
    );
  }

  if (!detail) {
    return <div className="min-h-screen bg-slate-50 p-8 text-slate-600">Loading document...</div>;
  }

  const totalPages = Math.max(1, detail.pages.length || detail.document.page_count);
  const activePageObj = detail.pages.find((p) => p.page_number === currentPage);

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <header className="bg-white border-b border-slate-200 px-4 sm:px-6 py-3.5 flex items-center justify-between">
        <div className="flex items-center gap-3 min-w-0">
          <Link
            href="/documents"
            className="inline-flex items-center gap-1 text-sm font-medium text-slate-600 hover:text-slate-900 shrink-0"
          >
            <ArrowLeft className="w-4 h-4" /> Documents
          </Link>
          <span className="text-slate-300">|</span>
          <h1 className="font-bold text-slate-900 truncate">{detail.document.title}</h1>
        </div>
        <span className="text-xs font-semibold px-2.5 py-1 rounded-full bg-sky-50 text-sky-800 border border-sky-200 capitalize">
          {detail.document.document_category}
        </span>
      </header>

      <div className="flex-1 grid grid-cols-1 lg:grid-cols-12 gap-6 max-w-7xl w-full mx-auto p-4 sm:p-6">
        {/* Left Pane: Original Preview & Extracted Text */}
        <section className="lg:col-span-7 bg-white rounded-2xl border border-slate-200 flex flex-col overflow-hidden shadow-xs">
          <div className="px-4 py-3 border-b border-slate-200 flex flex-wrap items-center justify-between gap-2 bg-slate-50">
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setViewMode("preview")}
                className={`px-3 py-1.5 rounded-lg text-sm font-semibold ${
                  viewMode === "preview"
                    ? "bg-sky-600 text-white"
                    : "bg-white text-slate-700 border border-slate-300"
                }`}
              >
                Original Preview
              </button>
              <button
                type="button"
                onClick={() => setViewMode("text")}
                className={`px-3 py-1.5 rounded-lg text-sm font-semibold ${
                  viewMode === "text"
                    ? "bg-sky-600 text-white"
                    : "bg-white text-slate-700 border border-slate-300"
                }`}
              >
                Extracted Page Text
              </button>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={currentPage <= 1}
                onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
                className="p-1.5 rounded-lg border border-slate-300 bg-white disabled:opacity-40"
                aria-label="Previous Page"
              >
                <ChevronLeft className="w-4 h-4" />
              </button>
              <span className="text-sm font-semibold text-slate-700">
                Page {currentPage} of {totalPages}
              </span>
              <button
                type="button"
                disabled={currentPage >= totalPages}
                onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
                className="p-1.5 rounded-lg border border-slate-300 bg-white disabled:opacity-40"
                aria-label="Next Page"
              >
                <ChevronRight className="w-4 h-4" />
              </button>
            </div>
          </div>

          <div className="flex-1 p-5 overflow-auto min-h-[420px]">
            {viewMode === "preview" && detail.signed_url ? (
              detail.document.file_type === "pdf" ? (
                <iframe
                  src={`${detail.signed_url}#page=${currentPage}`}
                  title={detail.document.title}
                  className="w-full h-[540px] rounded-xl border border-slate-200"
                />
              ) : (
                <img
                  src={detail.signed_url}
                  alt={detail.document.title}
                  className="max-w-full rounded-xl border border-slate-200 mx-auto"
                />
              )
            ) : (
              <div className="space-y-3">
                <div className="flex items-center justify-between text-xs text-slate-500">
                  <span className="inline-flex items-center gap-1">
                    <FileText className="w-3.5 h-3.5" />
                    Method: {activePageObj?.extraction_method ?? "unknown"}
                  </span>
                  {activePageObj?.ocr_used && (
                    <span className="px-2 py-0.5 rounded bg-amber-50 text-amber-800 border border-amber-200">
                      OCR Applied
                    </span>
                  )}
                </div>
                <pre className="whitespace-pre-wrap font-sans text-base text-slate-800 leading-relaxed bg-slate-50 p-4 rounded-xl border border-slate-200">
                  {activePageObj?.extracted_text || "No text available for this page."}
                </pre>
              </div>
            )}
          </div>
        </section>

        {/* Right Pane: Lab Table, Explanation Style & Open in Chat */}
        <aside className="lg:col-span-5 bg-white rounded-2xl border border-slate-200 p-6 flex flex-col justify-between shadow-xs space-y-6">
          <div>
            {labValues.length > 0 && (
              <div className="mb-6">
                <h2 className="text-lg font-bold text-slate-900 mb-2">Extracted Lab Values</h2>
                <LabResultsTable
                  documentId={detail.document.id}
                  values={labValues}
                  onSelectPage={(p) => {
                    setCurrentPage(p);
                    setViewMode("text");
                  }}
                />
              </div>
            )}

            {legalAnalysis && (
              <div className="mb-6">
                <h2 className="text-lg font-bold text-slate-900 mb-2">Legal Breakdown</h2>
                <LegalAnalysisPanel
                  documentId={detail.document.id}
                  analysis={legalAnalysis}
                  onSelectPage={(p) => {
                    setCurrentPage(p);
                    setViewMode("text");
                  }}
                />
              </div>
            )}

            <h2 className="text-xl font-bold text-slate-900">Understand This Document</h2>
            <p className="text-slate-600 mt-1 text-base">
              Select how you want ReportVaani to explain this document, then open it in the
              multilingual voice-first chat.
            </p>

            <div className="mt-6 space-y-3">
              {EXPLANATION_STYLES.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setStyle(item.id)}
                  className={`w-full text-left p-4 rounded-xl border transition-all ${
                    style === item.id
                      ? "border-sky-600 bg-sky-50 ring-2 ring-sky-200"
                      : "border-slate-200 hover:border-slate-300"
                  }`}
                >
                  <div className="font-bold text-slate-900">{item.label}</div>
                  <div className="text-sm text-slate-600 mt-0.5">{item.desc}</div>
                </button>
              ))}
            </div>
          </div>

          <button
            type="button"
            onClick={() => router.push(`/chat?doc=${detail.document.id}&style=${style}`)}
            className="mt-8 w-full inline-flex items-center justify-center gap-2 rounded-xl bg-sky-600 hover:bg-sky-700 text-white py-3.5 text-base font-semibold shadow-sm transition-colors"
          >
            <MessageSquare className="w-5 h-5" />
            Explain in Chat ({style})
          </button>
        </aside>
      </div>
    </div>
  );
}
