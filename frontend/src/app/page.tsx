import Link from "next/link";
import {
  FileText,
  Languages,
  MessageSquareHeart,
  Mic,
  ShieldCheck,
  TrendingUp,
  ArrowRight,
  Scale,
} from "lucide-react";
import { SUPPORTED_LANGUAGES } from "@/lib/languages";

export default function LandingPage() {
  return (
    <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900">
      {/* Top Navbar */}
      <header className="sticky top-0 z-30 bg-white/95 backdrop-blur border-b border-slate-200">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-sky-600 text-white flex items-center justify-center font-bold text-lg shadow-sm">
              R
            </div>
            <div>
              <span className="font-bold text-lg tracking-tight text-slate-900">REPORTVAANI</span>
              <span className="hidden sm:inline-block ml-2 text-xs font-medium text-teal-700 bg-teal-50 px-2 py-0.5 rounded-full border border-teal-200">
                Voice-First AI
              </span>
            </div>
          </Link>

          <nav className="flex items-center gap-3 sm:gap-5">
            <Link href="/privacy" className="text-sm font-medium text-slate-600 hover:text-slate-900">
              Privacy
            </Link>
            <Link href="/login" className="text-sm font-medium text-slate-700 hover:text-sky-700">
              Log in
            </Link>
            <Link
              href="/chat"
              className="inline-flex items-center gap-1.5 rounded-xl bg-sky-600 hover:bg-sky-700 text-white px-4 py-2 text-sm font-semibold shadow-sm transition-colors"
            >
              Open Chat
              <ArrowRight className="w-4 h-4" />
            </Link>
          </nav>
        </div>
      </header>

      {/* Hero */}
      <main className="flex-1">
        <section className="max-w-6xl mx-auto px-4 sm:px-6 pt-14 pb-16 text-center">
          <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-sky-50 border border-sky-200 text-sky-800 text-sm font-medium mb-6">
            <Languages className="w-4 h-4" />
            8 Indian Languages • Voice-First • Built for Families &amp; Seniors
          </div>

          <h1 className="text-4xl sm:text-5xl font-extrabold tracking-tight text-slate-900 max-w-3xl mx-auto leading-tight">
            DON&apos;T JUST READ IT.{" "}
            <span className="text-sky-700">UNDERSTAND IT.</span>
          </h1>

          <p className="mt-5 text-lg sm:text-xl text-slate-600 max-w-2xl mx-auto">
            Ask health questions by voice or text, or upload medical lab reports and legal
            documents to get clear, page-cited explanations in your own language.
          </p>

          <div className="mt-8 flex flex-col sm:flex-row items-center justify-center gap-4">
            <Link
              href="/chat"
              className="w-full sm:w-auto inline-flex items-center justify-center gap-2 rounded-xl bg-sky-600 hover:bg-sky-700 text-white px-7 py-3.5 text-base font-semibold shadow-md transition-colors"
            >
              <MessageSquareHeart className="w-5 h-5" />
              Start Asking Now
            </Link>
            <Link
              href="/signup"
              className="w-full sm:w-auto inline-flex items-center justify-center gap-2 rounded-xl bg-white hover:bg-slate-100 text-slate-800 border border-slate-300 px-7 py-3.5 text-base font-semibold transition-colors"
            >
              Create Free Account
            </Link>
          </div>

          {/* Language Pills */}
          <div className="mt-10 flex flex-wrap items-center justify-center gap-2.5 max-w-2xl mx-auto">
            {SUPPORTED_LANGUAGES.map((lang) => (
              <span
                key={lang.code}
                className="px-3.5 py-1.5 rounded-lg bg-white border border-slate-200 text-slate-700 text-sm font-medium shadow-xs"
              >
                {lang.nativeName}{" "}
                <span className="text-slate-400 text-xs">({lang.nameEn})</span>
              </span>
            ))}
          </div>
        </section>

        {/* Feature Grid */}
        <section className="max-w-6xl mx-auto px-4 sm:px-6 pb-20">
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-xs">
              <div className="w-11 h-11 rounded-xl bg-sky-50 text-sky-700 flex items-center justify-center mb-4">
                <Mic className="w-6 h-6" />
              </div>
              <h2 className="text-lg font-bold text-slate-900">Voice-First Conversations</h2>
              <p className="mt-2 text-slate-600 text-base">
                Speak naturally in Telugu, Hindi, Tamil, English, or any of 8 languages—even mixing
                English medical terms. Listen to responses with adjustable speed.
              </p>
            </div>

            <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-xs">
              <div className="w-11 h-11 rounded-xl bg-teal-50 text-teal-700 flex items-center justify-center mb-4">
                <FileText className="w-6 h-6" />
              </div>
              <h2 className="text-lg font-bold text-slate-900">Page-Cited Explanations</h2>
              <p className="mt-2 text-slate-600 text-base">
                Attach PDFs, scanned lab photos, or DOCX files right inside the chat. Every answer
                cites <span className="font-mono text-sm bg-slate-100 px-1.5 py-0.5 rounded">[Page X]</span>{" "}
                so you can verify the exact source.
              </p>
            </div>

            <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-xs">
              <div className="w-11 h-11 rounded-xl bg-indigo-50 text-indigo-700 flex items-center justify-center mb-4">
                <TrendingUp className="w-6 h-6" />
              </div>
              <h2 className="text-lg font-bold text-slate-900">Report Comparison</h2>
              <p className="mt-2 text-slate-600 text-base">
                Compare CBC, Blood Sugar, Lipid, Thyroid, LFT, and KFT reports across dates with
                unit-checked charts and plain-language trend summaries.
              </p>
            </div>

            <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-xs">
              <div className="w-11 h-11 rounded-xl bg-amber-50 text-amber-700 flex items-center justify-center mb-4">
                <Scale className="w-6 h-6" />
              </div>
              <h2 className="text-lg font-bold text-slate-900">Legal Document Reader</h2>
              <p className="mt-2 text-slate-600 text-base">
                Extract parties, deadlines, obligations, and plain-language clause summaries from
                rental agreements and legal notices.
              </p>
            </div>

            <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-xs md:col-span-2 lg:col-span-2 flex flex-col justify-between">
              <div>
                <div className="w-11 h-11 rounded-xl bg-emerald-50 text-emerald-700 flex items-center justify-center mb-4">
                  <ShieldCheck className="w-6 h-6" />
                </div>
                <h2 className="text-lg font-bold text-slate-900">Medical &amp; Privacy Guardrails</h2>
                <p className="mt-2 text-slate-600 text-base">
                  ReportVaani never diagnoses diseases or prescribes medicines. Your files are stored
                  privately with strict Row Level Security (<code className="text-sm">auth.uid() = user_id</code>),
                  and untrusted document text is isolated from system instructions.
                </p>
              </div>
              <div className="mt-4">
                <Link href="/privacy" className="text-sm font-semibold text-sky-700 hover:underline">
                  Read our Privacy &amp; Safety Architecture →
                </Link>
              </div>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-slate-200 bg-white py-6 text-center text-sm text-slate-500">
        REPORTVAANI — Informational AI assistant. Always consult a qualified doctor or advocate for medical or legal decisions.
      </footer>
    </div>
  );
}
