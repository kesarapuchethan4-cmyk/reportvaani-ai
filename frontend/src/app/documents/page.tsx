"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { API_BASE_URL, getValidAccessToken } from "@/lib/auth";
import {
  DocumentUploader,
  UploadedDocumentInfo,
} from "@/components/documents/DocumentUploader";
import {
  ArrowLeft,
  FileText,
  MessageSquare,
  Search,
  Trash2,
  Eye,
} from "lucide-react";

export default function DocumentsLibraryPage() {
  const [documents, setDocuments] = useState<UploadedDocumentInfo[]>([]);
  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState<string>("all");
  const [loading, setLoading] = useState(true);
  const [deleteTarget, setDeleteTarget] = useState<UploadedDocumentInfo | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function fetchDocs() {
    setLoading(true);
    setError(null);
    const token = await getValidAccessToken();
    if (!token) {
      setLoading(false);
      return;
    }
    try {
      const res = await fetch(`${API_BASE_URL}/api/v1/documents`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      setDocuments(data.documents ?? []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load documents.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void fetchDocs();
  }, []);

  async function confirmDelete() {
    if (!deleteTarget) return;
    const token = await getValidAccessToken();
    if (!token) return;

    const res = await fetch(`${API_BASE_URL}/api/v1/documents/${deleteTarget.id}`, {
      method: "DELETE",
      headers: { Authorization: `Bearer ${token}` },
    });
    if (res.ok) {
      setDocuments((prev) => prev.filter((d) => d.id !== deleteTarget.id));
    }
    setDeleteTarget(null);
  }

  const filtered = useMemo(() => {
    return documents.filter((d) => {
      const matchesSearch = d.title.toLowerCase().includes(search.toLowerCase());
      const matchesCat = categoryFilter === "all" || d.document_category === categoryFilter;
      return matchesSearch && matchesCat;
    });
  }, [documents, search, categoryFilter]);

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="bg-white border-b border-slate-200 px-4 sm:px-8 py-4">
        <div className="max-w-6xl mx-auto flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Link
              href="/chat"
              className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900"
            >
              <ArrowLeft className="w-4 h-4" /> Back to Chat
            </Link>
            <span className="text-slate-300">|</span>
            <h1 className="text-xl font-bold text-slate-900">My Documents</h1>
          </div>
          <Link
            href="/compare"
            className="text-sm font-semibold text-sky-700 hover:underline"
          >
            Compare Medical Reports →
          </Link>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-4 sm:px-8 py-8 space-y-8">
        <DocumentUploader
          onUploaded={(doc) => setDocuments((prev) => [doc, ...prev])}
        />

        {/* Search & Filter */}
        <div className="flex flex-col sm:flex-row gap-3 items-stretch sm:items-center justify-between">
          <div className="relative flex-1 max-w-md">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-3.5" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search uploaded documents..."
              className="w-full rounded-xl border border-slate-300 bg-white pl-10 pr-4 py-2.5 text-base focus:border-sky-600 focus:outline-none"
            />
          </div>
          <div className="flex gap-2">
            {["all", "medical", "legal", "general"].map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => setCategoryFilter(cat)}
                className={`px-3.5 py-2 rounded-xl text-sm font-semibold capitalize border transition-colors ${
                  categoryFilter === cat
                    ? "bg-sky-600 text-white border-sky-600"
                    : "bg-white text-slate-700 border-slate-300 hover:bg-slate-100"
                }`}
              >
                {cat}
              </button>
            ))}
          </div>
        </div>

        {error && (
          <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-red-800 text-sm">
            {error}
          </div>
        )}

        {loading ? (
          <p className="text-slate-500">Loading your documents...</p>
        ) : filtered.length === 0 ? (
          <div className="bg-white rounded-2xl border border-slate-200 p-10 text-center text-slate-600">
            No documents found. Upload a medical report, legal notice, or PDF above to get started.
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {filtered.map((doc) => (
              <div
                key={doc.id}
                className="bg-white rounded-2xl border border-slate-200 p-5 flex flex-col justify-between shadow-xs"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div className="w-10 h-10 rounded-xl bg-sky-50 text-sky-700 flex items-center justify-center shrink-0">
                      <FileText className="w-5 h-5" />
                    </div>
                    <span
                      className={`text-xs font-semibold px-2.5 py-1 rounded-full capitalize ${
                        doc.status === "completed" || doc.status === "ready"
                          ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                          : doc.status === "failed"
                          ? "bg-red-50 text-red-700 border border-red-200"
                          : "bg-amber-50 text-amber-700 border border-amber-200"
                      }`}
                    >
                      {doc.status}
                    </span>
                  </div>

                  <h2 className="mt-3 font-bold text-slate-900 truncate" title={doc.title}>
                    {doc.title}
                  </h2>
                  <p className="text-sm text-slate-500 mt-1 capitalize">
                    {doc.document_category} • {doc.page_count}{" "}
                    {doc.page_count === 1 ? "page" : "pages"} • {doc.file_type.toUpperCase()}
                  </p>
                  <p className="text-xs text-slate-400 mt-1">
                    {new Date(doc.created_at).toLocaleDateString()}
                  </p>
                </div>

                <div className="mt-5 pt-4 border-t border-slate-100 flex items-center justify-between gap-2">
                  <Link
                    href={`/documents/${doc.id}`}
                    className="inline-flex items-center gap-1.5 text-sm font-semibold text-slate-700 hover:text-sky-700"
                  >
                    <Eye className="w-4 h-4" /> View
                  </Link>
                  <Link
                    href={`/chat?doc=${doc.id}`}
                    className="inline-flex items-center gap-1.5 text-sm font-semibold text-sky-700 hover:underline"
                  >
                    <MessageSquare className="w-4 h-4" /> Open in Chat
                  </Link>
                  <button
                    type="button"
                    onClick={() => setDeleteTarget(doc)}
                    className="p-1.5 rounded-lg text-slate-400 hover:text-red-600 hover:bg-red-50"
                    aria-label={`Delete ${doc.title}`}
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </main>

      {/* Delete Confirmation Modal */}
      {deleteTarget && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 shadow-xl">
            <h3 className="text-lg font-bold text-slate-900">Delete document?</h3>
            <p className="text-slate-600 mt-2 text-sm">
              This will permanently remove <strong>{deleteTarget.title}</strong>, its extracted pages,
              and indexed chunks.
            </p>
            <div className="mt-6 flex justify-end gap-3">
              <button
                type="button"
                onClick={() => setDeleteTarget(null)}
                className="px-4 py-2 rounded-xl border border-slate-300 text-sm font-semibold text-slate-700"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => void confirmDelete()}
                className="px-4 py-2 rounded-xl bg-red-600 hover:bg-red-700 text-white text-sm font-semibold"
              >
                Delete Permanently
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
