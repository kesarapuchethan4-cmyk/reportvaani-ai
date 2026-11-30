"use client";

import { useRef, useState } from "react";
import { API_BASE_URL, getValidAccessToken } from "@/lib/auth";
import {
  Camera,
  CheckCircle2,
  FileUp,
  Loader2,
  AlertTriangle,
  RotateCcw,
} from "lucide-react";

export type UploadStage =
  | "idle"
  | "validating"
  | "uploading"
  | "extracting"
  | "indexing"
  | "ready"
  | "error";

const ALLOWED_EXTS = [".pdf", ".jpg", ".jpeg", ".png", ".webp", ".docx", ".txt"];
const MAX_BYTES = 20 * 1024 * 1024;

export interface UploadedDocumentInfo {
  id: string;
  title: string;
  file_type: string;
  document_category: string;
  page_count: number;
  status: string;
  created_at: string;
}

interface DocumentUploaderProps {
  onUploaded?: (doc: UploadedDocumentInfo) => void;
  compact?: boolean;
}

const STAGE_LABELS: Record<UploadStage, string> = {
  idle: "Ready to upload",
  validating: "Validating file...",
  uploading: "Uploading securely...",
  extracting: "Extracting Text & OCR...",
  indexing: "Indexing pages...",
  ready: "Ready",
  error: "Upload failed",
};

export function DocumentUploader({ onUploaded, compact = false }: DocumentUploaderProps) {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const cameraInputRef = useRef<HTMLInputElement>(null);
  const [stage, setStage] = useState<UploadStage>("idle");
  const [error, setError] = useState<string | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [lastFile, setLastFile] = useState<File | null>(null);

  async function processFile(file: File) {
    setLastFile(file);
    setError(null);
    setStage("validating");

    const ext = "." + (file.name.split(".").pop()?.toLowerCase() ?? "");
    if (!ALLOWED_EXTS.includes(ext)) {
      setStage("error");
      setError(`Unsupported format "${ext}". Please upload PDF, JPG, JPEG, PNG, DOCX, or TXT.`);
      return;
    }
    if (file.size > MAX_BYTES) {
      setStage("error");
      setError("File exceeds the 20 MB maximum size limit.");
      return;
    }

    const token = await getValidAccessToken();
    if (!token) {
      setStage("error");
      setError("Please sign in to upload and store documents securely.");
      return;
    }

    try {
      setStage("uploading");
      const formData = new FormData();
      formData.append("file", file);

      const stageTimer1 = setTimeout(() => setStage("extracting"), 500);
      const stageTimer2 = setTimeout(() => setStage("indexing"), 1400);

      const res = await fetch(`${API_BASE_URL}/api/v1/documents/upload`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
        },
        body: formData,
      });

      clearTimeout(stageTimer1);
      clearTimeout(stageTimer2);

      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}));
        throw new Error(errBody.detail || `Upload failed (HTTP ${res.status})`);
      }

      const data: UploadedDocumentInfo = await res.json();
      setStage("ready");
      onUploaded?.(data);
    } catch (err) {
      setStage("error");
      setError(err instanceof Error ? err.message : "Failed to upload document.");
    }
  }

  function handleDrop(e: React.DragEvent) {
    e.preventDefault();
    setDragActive(false);
    const file = e.dataTransfer.files?.[0];
    if (file) void processFile(file);
  }

  const isBusy =
    stage === "validating" ||
    stage === "uploading" ||
    stage === "extracting" ||
    stage === "indexing";

  return (
    <div className="w-full">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={handleDrop}
        className={`rounded-2xl border-2 border-dashed transition-colors ${
          compact ? "p-4" : "p-7"
        } ${
          dragActive
            ? "border-sky-600 bg-sky-50"
            : "border-slate-300 bg-white hover:border-sky-400"
        }`}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,.jpg,.jpeg,.png,.webp,.docx,.txt"
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) void processFile(f);
            e.target.value = "";
          }}
        />
        <input
          ref={cameraInputRef}
          type="file"
          accept="image/*"
          capture="environment"
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) void processFile(f);
            e.target.value = "";
          }}
        />

        <div className="flex flex-col items-center text-center gap-3">
          <div className="w-12 h-12 rounded-xl bg-sky-50 text-sky-700 flex items-center justify-center">
            {isBusy ? (
              <Loader2 className="w-6 h-6 animate-spin" />
            ) : stage === "ready" ? (
              <CheckCircle2 className="w-6 h-6 text-emerald-600" />
            ) : (
              <FileUp className="w-6 h-6" />
            )}
          </div>

          <div>
            <p className="font-semibold text-slate-900">
              {isBusy || stage === "ready"
                ? STAGE_LABELS[stage]
                : "Drag & drop your medical report or legal document"}
            </p>
            <p className="text-sm text-slate-500 mt-1">
              PDF, JPG, PNG, DOCX, TXT • Max 20 MB
            </p>
          </div>

          <div className="flex flex-wrap items-center justify-center gap-3 mt-1">
            <button
              type="button"
              disabled={isBusy}
              onClick={() => fileInputRef.current?.click()}
              className="rounded-xl bg-sky-600 hover:bg-sky-700 disabled:opacity-50 text-white px-4 py-2 text-sm font-semibold transition-colors"
            >
              Choose File
            </button>
            <button
              type="button"
              disabled={isBusy}
              onClick={() => cameraInputRef.current?.click()}
              className="inline-flex items-center gap-1.5 rounded-xl bg-slate-100 hover:bg-slate-200 disabled:opacity-50 text-slate-800 px-4 py-2 text-sm font-semibold transition-colors"
            >
              <Camera className="w-4 h-4" />
              Take Photo
            </button>
          </div>
        </div>
      </div>

      {error && (
        <div className="mt-3 p-3.5 rounded-xl bg-red-50 border border-red-200 text-red-900 text-sm flex items-start justify-between gap-3">
          <div className="flex items-start gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-red-700" />
            <span>{error}</span>
          </div>
          {lastFile && (
            <button
              type="button"
              onClick={() => void processFile(lastFile)}
              className="inline-flex items-center gap-1 text-xs font-semibold text-red-800 hover:underline shrink-0"
            >
              <RotateCcw className="w-3.5 h-3.5" /> Retry
            </button>
          )}
        </div>
      )}
    </div>
  );
}
