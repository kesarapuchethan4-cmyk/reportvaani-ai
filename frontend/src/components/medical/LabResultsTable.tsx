"use client";

import Link from "next/link";
import { MessageSquare } from "lucide-react";

export interface LabValueItem {
  panel_name: string;
  test_name: string;
  normalized_test_key: string;
  canonical_test_name: string;
  observed_value: number | null;
  observed_value_text: string;
  unit: string;
  reference_range: string;
  status_flag: "normal" | "high" | "low" | "borderline" | "unknown";
  page_number: number;
}

const STATUS_BADGE: Record<string, string> = {
  normal: "bg-emerald-50 text-emerald-800 border-emerald-200",
  high: "bg-red-50 text-red-800 border-red-200",
  low: "bg-amber-50 text-amber-900 border-amber-200",
  borderline: "bg-orange-50 text-orange-800 border-orange-200",
  unknown: "bg-slate-100 text-slate-700 border-slate-200",
};

export function LabResultsTable({
  documentId,
  values,
  onSelectPage,
}: {
  documentId: string;
  values: LabValueItem[];
  onSelectPage?: (page: number) => void;
}) {
  if (values.length === 0) {
    return (
      <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 text-sm text-slate-600">
        No structured lab values detected on this document.
      </div>
    );
  }

  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
      <table className="w-full text-sm text-left border-collapse">
        <thead>
          <tr className="bg-slate-50 border-b border-slate-200 text-slate-600">
            <th className="py-2.5 px-3">Test</th>
            <th className="py-2.5 px-3">Value</th>
            <th className="py-2.5 px-3">Reference Range</th>
            <th className="py-2.5 px-3">Status</th>
            <th className="py-2.5 px-3">Source</th>
            <th className="py-2.5 px-3 text-right">Action</th>
          </tr>
        </thead>
        <tbody>
          {values.map((v, idx) => (
            <tr key={`${v.normalized_test_key}-${v.page_number}-${idx}`} className="border-b border-slate-100">
              <td className="py-2.5 px-3">
                <div className="font-semibold text-slate-900">{v.canonical_test_name}</div>
                <div className="text-xs text-slate-500">{v.panel_name}</div>
              </td>
              <td className="py-2.5 px-3 font-bold text-slate-900">
                {v.observed_value_text} {v.unit}
              </td>
              <td className="py-2.5 px-3 text-slate-600">
                {v.reference_range || "Not printed"}
              </td>
              <td className="py-2.5 px-3">
                <span
                  className={`inline-block px-2.5 py-0.5 rounded-full text-xs font-semibold capitalize border ${
                    STATUS_BADGE[v.status_flag] ?? STATUS_BADGE.unknown
                  }`}
                >
                  {v.status_flag}
                </span>
              </td>
              <td className="py-2.5 px-3">
                <button
                  type="button"
                  onClick={() => onSelectPage?.(v.page_number)}
                  className="text-xs font-semibold text-sky-700 bg-sky-50 px-2 py-0.5 rounded border border-sky-200 hover:bg-sky-100"
                >
                  [Page {v.page_number}]
                </button>
              </td>
              <td className="py-2.5 px-3 text-right">
                <Link
                  href={`/chat?doc=${documentId}&prompt=${encodeURIComponent(
                    `Explain my ${v.canonical_test_name} value of ${v.observed_value_text} ${v.unit} (Page ${v.page_number})`
                  )}`}
                  className="inline-flex items-center gap-1 text-xs font-semibold text-sky-700 hover:underline"
                >
                  <MessageSquare className="w-3.5 h-3.5" /> Explain This Test
                </Link>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
