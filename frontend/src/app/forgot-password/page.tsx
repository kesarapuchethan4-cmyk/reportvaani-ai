"use client";

import Link from "next/link";
import { ArrowLeft, Info } from "lucide-react";

export default function ForgotPasswordPage() {
  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50 px-4 py-12">
      <div className="w-full max-w-md bg-white rounded-2xl border border-slate-200 shadow-sm p-8 space-y-4">
        <Link href="/login" className="inline-flex items-center gap-1.5 text-sm text-slate-600 hover:text-slate-900">
          <ArrowLeft className="w-4 h-4" /> Back to Login
        </Link>

        <h1 className="text-2xl font-bold text-slate-900">Local Account Recovery</h1>
        <div className="p-4 rounded-xl bg-sky-50 border border-sky-200 text-sky-900 text-sm flex gap-2.5">
          <Info className="w-5 h-5 shrink-0 mt-0.5" />
          <span>
            ReportVaani is running with local SQLite authentication (no external email service).
            You can create a new account anytime on the{" "}
            <Link href="/signup" className="font-semibold underline">
              Sign Up
            </Link>{" "}
            page.
          </span>
        </div>
      </div>
    </div>
  );
}
