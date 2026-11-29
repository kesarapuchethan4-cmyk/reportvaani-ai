import Link from "next/link";
import { ArrowLeft, Lock, ShieldAlert, Stethoscope, Scale } from "lucide-react";

export default function PrivacyPage() {
  return (
    <div className="min-h-screen bg-slate-50 py-12 px-4">
      <div className="max-w-3xl mx-auto bg-white rounded-2xl border border-slate-200 shadow-sm p-6 sm:p-10">
        <Link href="/" className="inline-flex items-center gap-1.5 text-sm text-slate-600 hover:text-slate-900 mb-6">
          <ArrowLeft className="w-4 h-4" /> Back to Home
        </Link>

        <h1 className="text-3xl font-bold text-slate-900">Privacy, Security &amp; Safety</h1>
        <p className="mt-2 text-slate-600">
          ReportVaani is engineered from the ground up to protect sensitive medical reports and
          legal documents.
        </p>

        <div className="mt-8 space-y-6">
          <section className="p-5 rounded-xl bg-slate-50 border border-slate-200">
            <div className="flex items-center gap-2.5 font-bold text-slate-900 text-lg">
              <Lock className="w-5 h-5 text-sky-700" />
              Strict Data Isolation (Row Level Security)
            </div>
            <p className="mt-2 text-slate-700">
              Every document, extracted page, vector chunk, conversation, and medical value is
              protected by PostgreSQL Row Level Security (<code className="text-sm">auth.uid() = user_id</code>)
              and stored in a private Supabase Storage bucket (<code className="text-sm">user-documents</code>).
              API keys never leave the backend server.
            </p>
          </section>

          <section className="p-5 rounded-xl bg-slate-50 border border-slate-200">
            <div className="flex items-center gap-2.5 font-bold text-slate-900 text-lg">
              <ShieldAlert className="w-5 h-5 text-amber-700" />
              Prompt-Injection Defense
            </div>
            <p className="mt-2 text-slate-700">
              All extracted document text is isolated inside{" "}
              <code className="text-sm">&lt;untrusted_document&gt;</code> delimiters so embedded text
              inside a PDF or image can never override safety instructions.
            </p>
          </section>

          <section className="p-5 rounded-xl bg-sky-50 border border-sky-200">
            <div className="flex items-center gap-2.5 font-bold text-sky-950 text-lg">
              <Stethoscope className="w-5 h-5 text-sky-700" />
              Medical Disclaimer
            </div>
            <p className="mt-2 text-sky-900">
              ReportVaani does not diagnose diseases, prescribe medications, or replace a qualified
              doctor. Lab values are always explained alongside their printed reference ranges, and
              cross-report comparisons validate unit compatibility before comparing numbers.
            </p>
          </section>

          <section className="p-5 rounded-xl bg-teal-50 border border-teal-200">
            <div className="flex items-center gap-2.5 font-bold text-teal-950 text-lg">
              <Scale className="w-5 h-5 text-teal-700" />
              Legal Disclaimer
            </div>
            <p className="mt-2 text-teal-900">
              Plain-language explanations of contracts, rental agreements, or legal notices are for
              comprehension only and do not constitute legal advice from a qualified advocate.
            </p>
          </section>
        </div>
      </div>
    </div>
  );
}
