"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  API_BASE_URL,
  clearSession,
  getStoredUser,
  getValidAccessToken,
} from "@/lib/auth";
import {
  EXPLANATION_STYLES,
  ExplanationStyle,
  LanguageCode,
  SUPPORTED_LANGUAGES,
  getLanguageOption,
} from "@/lib/languages";
import { useVoiceAssistant } from "@/hooks/useVoiceAssistant";
import { VoiceControlsBar } from "@/components/voice/VoiceControlsBar";
import {
  Copy,
  FileText,
  Menu,
  Mic,
  MicOff,
  Paperclip,
  Pencil,
  Plus,
  RefreshCw,
  Send,
  Sparkles,
  Square,
  Trash2,
  Volume2,
  VolumeX,
  X,
  FolderOpen,
  LogIn,
  LogOut,
  TrendingUp,
  Settings,
  User,
} from "lucide-react";

export interface CitationItem {
  document_id: string;
  document_title: string;
  page_number: number;
  excerpt: string;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations?: CitationItem[];
  follow_up_chips?: string[];
  show_upload_cta?: boolean;
  document_ids?: string[];
}

export interface ConversationItem {
  id: string;
  title: string;
  language: LanguageCode;
  explanation_style: ExplanationStyle;
  attached_document_ids: string[];
  updated_at: string;
}

interface AttachedDoc {
  id: string;
  title: string;
  page_count?: number;
}

const STARTER_PROMPTS_BY_LANG: Record<string, { label: string; prompt: string }[]> = {
  en: [
    { label: "Symptom Guidance", prompt: "I have a fever and body ache — what should I do?" },
    { label: "Report Explanation", prompt: "Upload & explain my blood test report simply" },
    { label: "Medicine Info", prompt: "What is Paracetamol 650 used for and what are its side effects?" },
    { label: "Condition & Health", prompt: "Explain Diabetes, Thyroid, or BP in simple words" },
  ],
  te: [
    { label: "లక్షణాల మార్గదర్శనం", prompt: "నాకు జ్వరం మరియు ఒళ్ళు నొప్పులు ఉన్నాయి, ఏం చేయాలి?" },
    { label: "రిపోర్ట్ వివరణ", prompt: "నా బ్లడ్ టెస్ట్ రిపోర్ట్‌ను సులభంగా వివరించండి" },
    { label: "మందుల సమాచారం", prompt: "Paracetamol 650 ఎందుకు వాడతారు మరియు సైడ్ ఎఫెక్ట్స్ ఏమిటి?" },
    { label: "ఆరోగ్య అవగాహన", prompt: "Diabetes, Thyroid లేదా BP గురించి సులభంగా వివరించండి" },
  ],
  hi: [
    { label: "लक्षण मार्गदर्शन", prompt: "मुझे बुखार और शरीर में दर्द है, मुझे क्या करना चाहिए?" },
    { label: "रिपोर्ट स्पष्टीकरण", prompt: "मेरी ब्लड टेस्ट रिपोर्ट को आसान भाषा में समझाएं" },
    { label: "दवा की जानकारी", prompt: "Paracetamol 650 किस काम आती है और इसके साइड इफेक्ट्स क्या हैं?" },
    { label: "स्वास्थ्य और बीमारी", prompt: "Diabetes, Thyroid या BP को आसान शब्दों में समझाएं" },
  ],
};

function getStarterPrompts(lang: LanguageCode) {
  return STARTER_PROMPTS_BY_LANG[lang] ?? STARTER_PROMPTS_BY_LANG.en;
}

function renderCleanMessageText(raw: string): string {
  return raw
    .replace(/^#{1,6}\s+/gm, "")
    .replace(/\*\*([^*]+)\*\*/g, "$1")
    .replace(/\*([^*]+)\*/g, "$1")
    .replace(/`([^`]*)`/g, "$1")
    .trim();
}

function groupConversationsByDate(items: ConversationItem[]) {
  const now = new Date();
  const todayStart = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const weekStart = todayStart - 7 * 24 * 60 * 60 * 1000;

  const today: ConversationItem[] = [];
  const prev7: ConversationItem[] = [];
  const older: ConversationItem[] = [];

  for (const c of items) {
    const ts = new Date(c.updated_at).getTime();
    if (ts >= todayStart) today.push(c);
    else if (ts >= weekStart) prev7.push(c);
    else older.push(c);
  }
  return { today, prev7, older };
}

export function ChatWorkspace({ initialConversationId }: { initialConversationId?: string }) {
  const router = useRouter();
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [authUser, setAuthUser] = useState<{ email?: string; fullName?: string } | null>(null);
  const [conversations, setConversations] = useState<ConversationItem[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(initialConversationId ?? null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [attachedDocs, setAttachedDocs] = useState<AttachedDoc[]>([]);
  const [language, setLanguage] = useState<LanguageCode>("en");
  const [style, setStyle] = useState<ExplanationStyle>("simple");
  const [autoSpeak, setAutoSpeak] = useState(false);

  const [input, setInput] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [uploadingFile, setUploadingFile] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [editingConvId, setEditingConvId] = useState<string | null>(null);
  const [editingTitle, setEditingTitle] = useState("");
  const [citationPanel, setCitationPanel] = useState<CitationItem | null>(null);

  const abortRef = useRef<AbortController | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const loadedUidRef = useRef<string | null>(null);

  const voice = useVoiceAssistant({
    language,
    onTranscript: (text) => setInput(text),
    onAutoSend: (text) => void sendMessage(text),
  });
  const {
    activeProvider,
    isListening,
    isSpeaking,
    isPaused,
    speakingMsgId,
    voiceGender,
    setVoiceGender,
    speed,
    setSpeed,
    autoSendCountdown,
    setAutoSendCountdown,
    countdownSeconds,
    micError,
    clearMicError,
    toggleListening,
    speakText,
    togglePauseResume,
    stopSpeaking: stopSpeech,
    repeatLastReply,
  } = voice;

  useEffect(() => {
    if (typeof window !== "undefined") {
      const savedLang = localStorage.getItem("rv_language") as LanguageCode | null;
      const savedStyle = localStorage.getItem("rv_style") as ExplanationStyle | null;
      const savedAuto = localStorage.getItem("rv_auto_speak");
      if (savedLang) setLanguage(savedLang);
      if (savedStyle) setStyle(savedStyle);
      if (savedAuto) setAutoSpeak(savedAuto === "true");
    }

    const syncAuth = () => {
      const u = getStoredUser();
      if (u) {
        setAuthUser((prev) =>
          prev?.email === u.email && prev?.fullName === u.full_name
            ? prev
            : { email: u.email, fullName: u.full_name }
        );
        if (loadedUidRef.current !== u.id) {
          loadedUidRef.current = u.id;
          void loadConversations();
        }
      } else {
        loadedUidRef.current = null;
        setAuthUser(null);
      }
    };

    syncAuth();
    window.addEventListener("rv-auth-changed", syncAuth);
    window.addEventListener("storage", syncAuth);
    return () => {
      window.removeEventListener("rv-auth-changed", syncAuth);
      window.removeEventListener("storage", syncAuth);
    };
  }, []);

  async function handleSignOut() {
    await clearSession();
    setAuthUser(null);
    setConversations([]);
    startNewChat();
    router.push("/login");
  }

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isStreaming]);

  async function getAccessToken(): Promise<string | null> {
    return await getValidAccessToken();
  }

  async function loadConversations() {
    try {
      const token = await getAccessToken();
      if (!token) return;
      const res = await fetch(`${API_BASE_URL}/api/v1/conversations`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) {
        const data = await res.json();
        setConversations(data.conversations ?? []);
      }
    } catch {
      // Ignore transient network errors when backend is unreachable
    }
  }

  async function selectConversation(conv: ConversationItem) {
    setActiveConvId(conv.id);
    setLanguage(conv.language);
    setStyle(conv.explanation_style);
    const token = await getAccessToken();
    if (!token) return;
    const res = await fetch(`${API_BASE_URL}/api/v1/conversations/${conv.id}/messages`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (res.ok) {
      const data = await res.json();
      setMessages(data.messages ?? []);
    }
  }

  async function handleLanguageChange(nextLang: LanguageCode) {
    stopSpeech();
    setLanguage(nextLang);
    if (typeof window !== "undefined") {
      localStorage.setItem("rv_language", nextLang);
    }
    if (messages.length > 0) {
      try {
        const res = await fetch(`${API_BASE_URL}/api/v1/translate`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            texts: messages.map((m) => m.content),
            target_language: nextLang,
          }),
        });
        if (res.ok) {
          const data = await res.json();
          const translated: string[] = data.translations ?? [];
          if (translated.length === messages.length) {
            setMessages((prev) =>
              prev.map((m, idx) => ({ ...m, content: translated[idx] || m.content }))
            );
          }
        }
      } catch {
        // Keep existing messages if translation fails
      }
    }
  }

  function startNewChat() {
    stopSpeech();
    setActiveConvId(null);
    setMessages([]);
    setAttachedDocs([]);
    setCitationPanel(null);
  }

  async function handleAttachFile(file: File) {
    setUploadError(null);
    const token = await getAccessToken();
    if (!token) {
      setUploadError("Please sign in to upload documents.");
      return;
    }
    setUploadingFile(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await fetch(`${API_BASE_URL}/api/v1/documents/upload`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
        body: fd,
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || `Upload failed (${res.status})`);
      }
      const doc = await res.json();
      setAttachedDocs((prev) => [...prev, { id: doc.id, title: doc.title, page_count: doc.page_count }]);
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setUploadingFile(false);
    }
  }

  async function sendMessage(overrideText?: string, overrideStyle?: ExplanationStyle) {
    const text = (overrideText ?? input).trim();
    if (!text || isStreaming) return;

    stopSpeech();
    setInput("");

    const userMsg: ChatMessage = {
      id: `u-${Date.now()}`,
      role: "user",
      content: text,
      document_ids: attachedDocs.map((d) => d.id),
    };
    const assistantId = `a-${Date.now()}`;
    const assistantPlaceholder: ChatMessage = {
      id: assistantId,
      role: "assistant",
      content: "",
      citations: [],
      follow_up_chips: [],
    };
    setMessages((prev) => [...prev, userMsg, assistantPlaceholder]);

    const token = await getAccessToken();
    if (!token) {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantId
            ? {
                ...m,
                content:
                  "You are in **local preview mode** (not signed in). Sign in via `/login` to connect to the live backend streaming API, upload documents, and save conversation history.",
                follow_up_chips: ["Sign in to continue"],
              }
            : m
        )
      );
      return;
    }

    setIsStreaming(true);
    const controller = new AbortController();
    abortRef.current = controller;

    let finalText = "";
    try {
      const res = await fetch(`${API_BASE_URL}/api/v1/chat/stream`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          conversation_id: activeConvId,
          message: text,
          language,
          language_code: language,
          explanation_style: overrideStyle ?? style,
          document_ids: attachedDocs.map((d) => d.id),
        }),
        signal: controller.signal,
      });

      if (!res.ok || !res.body) {
        throw new Error(`Chat request failed (HTTP ${res.status})`);
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let currentEvent = "message";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() ?? "";

        for (const rawLine of lines) {
          const line = rawLine.trim();
          if (line.startsWith("event:")) {
            currentEvent = line.slice(6).trim();
          } else if (line.startsWith("data:")) {
            const payloadStr = line.slice(5).trim();
            if (!payloadStr) continue;
            const payload = JSON.parse(payloadStr);

            if (currentEvent === "meta" && payload.conversation_id) {
              setActiveConvId(payload.conversation_id);
            } else if (currentEvent === "token" && payload.text) {
              finalText += payload.text;
              setMessages((prev) =>
                prev.map((m) => (m.id === assistantId ? { ...m, content: finalText } : m))
              );
            } else if (currentEvent === "citations" || currentEvent === "cited_pages") {
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === assistantId ? { ...m, citations: payload.citations ?? [] } : m
                )
              );
            } else if (currentEvent === "follow_ups" || currentEvent === "suggested_actions") {
              const chips = payload.suggested_actions ?? payload.follow_ups ?? [];
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === assistantId ? { ...m, follow_up_chips: chips } : m
                )
              );
            } else if (currentEvent === "show_upload_cta") {
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === assistantId
                    ? { ...m, show_upload_cta: Boolean(payload.show_upload_cta) }
                    : m
                )
              );
            }
          }
        }
      }

      if (autoSpeak && finalText) {
        speakText(assistantId, finalText);
      }
      void loadConversations();
    } catch (err) {
      if ((err as { name?: string }).name !== "AbortError") {
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantId
              ? { ...m, content: finalText || "Sorry, something went wrong while streaming the response." }
              : m
          )
        );
      }
    } finally {
      setIsStreaming(false);
      abortRef.current = null;
    }
  }

  async function renameConversation(id: string) {
    const token = await getAccessToken();
    if (!token || !editingTitle.trim()) {
      setEditingConvId(null);
      return;
    }
    await fetch(`${API_BASE_URL}/api/v1/conversations/${id}`, {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ title: editingTitle.trim() }),
    });
    setEditingConvId(null);
    void loadConversations();
  }

  async function deleteConversation(id: string) {
    const token = await getAccessToken();
    if (!token) return;
    await fetch(`${API_BASE_URL}/api/v1/conversations/${id}`, {
      method: "DELETE",
      headers: { Authorization: `Bearer ${token}` },
    });
    if (activeConvId === id) startNewChat();
    void loadConversations();
  }

  const grouped = useMemo(() => groupConversationsByDate(conversations), [conversations]);

  return (
    <div className="h-screen flex bg-slate-50 text-slate-900 overflow-hidden">
      {/* Left Sidebar */}
      {sidebarOpen && (
        <aside className="w-72 bg-white border-r border-slate-200 flex flex-col shrink-0">
          <div className="p-3.5 border-b border-slate-200 flex items-center justify-between">
            <Link href="/" className="font-bold text-base text-sky-700 tracking-tight">
              REPORTVAANI
            </Link>
            <button
              type="button"
              onClick={startNewChat}
              className="inline-flex items-center gap-1 rounded-lg bg-sky-600 hover:bg-sky-700 text-white px-3 py-1.5 text-sm font-semibold"
            >
              <Plus className="w-4 h-4" /> New Chat
            </button>
          </div>

          <div className="flex-1 overflow-y-auto p-3 space-y-5">
            {[
              { label: "Today", items: grouped.today },
              { label: "Previous 7 Days", items: grouped.prev7 },
              { label: "Older", items: grouped.older },
            ].map(
              (group) =>
                group.items.length > 0 && (
                  <div key={group.label}>
                    <div className="text-xs font-semibold text-slate-400 uppercase px-2 mb-1.5">
                      {group.label}
                    </div>
                    <div className="space-y-1">
                      {group.items.map((c) => (
                        <div
                          key={c.id}
                          className={`group flex items-center justify-between rounded-xl px-2.5 py-2 text-sm cursor-pointer ${
                            activeConvId === c.id
                              ? "bg-sky-50 text-sky-900 font-semibold"
                              : "hover:bg-slate-100 text-slate-700"
                          }`}
                        >
                          {editingConvId === c.id ? (
                            <input
                              value={editingTitle}
                              onChange={(e) => setEditingTitle(e.target.value)}
                              onBlur={() => void renameConversation(c.id)}
                              onKeyDown={(e) => {
                                if (e.key === "Enter") void renameConversation(c.id);
                              }}
                              autoFocus
                              className="w-full bg-white border border-sky-400 rounded px-1.5 py-0.5 text-sm"
                            />
                          ) : (
                            <button
                              type="button"
                              onClick={() => void selectConversation(c)}
                              className="flex-1 text-left truncate"
                            >
                              {c.title}
                            </button>
                          )}
                          <div className="hidden group-hover:flex items-center gap-1 ml-1">
                            <button
                              type="button"
                              onClick={() => {
                                setEditingConvId(c.id);
                                setEditingTitle(c.title);
                              }}
                              className="p-1 text-slate-400 hover:text-slate-700"
                              aria-label="Rename conversation"
                            >
                              <Pencil className="w-3.5 h-3.5" />
                            </button>
                            <button
                              type="button"
                              onClick={() => void deleteConversation(c.id)}
                              className="p-1 text-slate-400 hover:text-red-600"
                              aria-label="Delete conversation"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )
            )}
          </div>

          <div className="p-3 border-t border-slate-200 space-y-1 text-sm">
            <Link
              href="/documents"
              className="flex items-center gap-2.5 px-3 py-2 rounded-xl hover:bg-slate-100 text-slate-700 font-medium"
            >
              <FolderOpen className="w-4 h-4 text-sky-700" /> My Documents
            </Link>
            <Link
              href="/compare"
              className="flex items-center gap-2.5 px-3 py-2 rounded-xl hover:bg-slate-100 text-slate-700 font-medium"
            >
              <TrendingUp className="w-4 h-4 text-teal-700" /> Compare Reports
            </Link>
            <Link
              href="/settings"
              className="flex items-center gap-2.5 px-3 py-2 rounded-xl hover:bg-slate-100 text-slate-700 font-medium"
            >
              <Settings className="w-4 h-4 text-slate-600" /> Settings &amp; Profile
            </Link>

            <div className="pt-2 mt-2 border-t border-slate-200">
              {authUser ? (
                <div className="space-y-2">
                  <div className="flex items-center gap-2 px-2 py-1 text-xs text-slate-700">
                    <User className="w-4 h-4 text-sky-700 shrink-0" />
                    <div className="min-w-0">
                      {authUser.fullName && (
                        <div className="font-bold text-slate-900 truncate">{authUser.fullName}</div>
                      )}
                      <div className="text-slate-500 truncate">{authUser.email}</div>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => void handleSignOut()}
                    className="w-full inline-flex items-center justify-center gap-2 rounded-xl border border-red-200 bg-red-50 hover:bg-red-100 text-red-700 px-3 py-2 text-sm font-semibold transition-colors"
                  >
                    <LogOut className="w-4 h-4" /> Sign Out
                  </button>
                </div>
              ) : (
                <Link
                  href="/login"
                  className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-sky-600 hover:bg-sky-700 text-white px-3 py-2.5 text-sm font-semibold shadow-xs transition-colors"
                >
                  <LogIn className="w-4 h-4" /> Sign In / Create Account
                </Link>
              )}
            </div>
          </div>
        </aside>
      )}

      {/* Main Column */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Header */}
        <header className="bg-white border-b border-slate-200 px-4 py-2.5 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={() => setSidebarOpen((s) => !s)}
              className="p-2 rounded-lg hover:bg-slate-100 text-slate-700"
              aria-label="Toggle sidebar"
            >
              <Menu className="w-5 h-5" />
            </button>
            <span className="font-semibold text-slate-800 hidden sm:inline">
              Voice-First Health &amp; Document Assistant
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Select Language"
              value={language}
              onChange={(e) => void handleLanguageChange(e.target.value as LanguageCode)}
              className="rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-sm font-semibold text-slate-800"
            >
              {SUPPORTED_LANGUAGES.map((l) => (
                <option key={l.code} value={l.code}>
                  {l.nativeName} ({l.nameEn})
                </option>
              ))}
            </select>

            <select
              aria-label="Explanation Style"
              value={style}
              onChange={(e) => setStyle(e.target.value as ExplanationStyle)}
              className="rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-sm font-semibold text-slate-800"
            >
              {EXPLANATION_STYLES.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.label}
                </option>
              ))}
            </select>

            <button
              type="button"
              onClick={() => {
                if (autoSpeak) stopSpeech();
                setAutoSpeak((a) => !a);
              }}
              className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-sm font-semibold border ${
                autoSpeak
                  ? "bg-teal-50 text-teal-800 border-teal-300"
                  : "bg-white text-slate-600 border-slate-300"
              }`}
            >
              {autoSpeak ? <Volume2 className="w-4 h-4" /> : <VolumeX className="w-4 h-4" />}
              Auto-Speak
            </button>

            {!authUser && (
              <Link
                href="/login"
                className="inline-flex items-center gap-1.5 rounded-xl bg-sky-600 hover:bg-sky-700 text-white px-3.5 py-1.5 text-sm font-semibold shadow-xs transition-colors"
              >
                <LogIn className="w-4 h-4" /> Sign In / Create Account
              </Link>
            )}
          </div>
        </header>

        {/* Main Canvas + Optional Citation Panel */}
        <div className="flex-1 flex min-h-0">
          <main className="flex-1 overflow-y-auto px-4 sm:px-8 py-6">
            <div className="max-w-3xl mx-auto space-y-6">
              {messages.length === 0 ? (
                <div className="pt-8 text-center">
                  <div className="w-14 h-14 rounded-2xl bg-sky-600 text-white flex items-center justify-center mx-auto font-bold text-2xl shadow-sm">
                    R
                  </div>
                  <h1 className="mt-4 text-2xl sm:text-3xl font-bold text-slate-900">
                    DON&apos;T JUST READ IT. UNDERSTAND IT.
                  </h1>
                  <p className="mt-2 text-slate-600">
                    Ask a health question by voice or text, or attach a medical or legal document
                    using the <strong>+</strong> button below.
                  </p>

                  <div className="mt-8 grid grid-cols-1 sm:grid-cols-2 gap-3 text-left">
                    {getStarterPrompts(language).map((item) => (
                      <button
                        key={item.prompt}
                        type="button"
                        onClick={() => void sendMessage(item.prompt)}
                        className="p-4 rounded-2xl bg-white border border-slate-200 hover:border-sky-400 hover:bg-sky-50/40 text-slate-800 transition-colors shadow-xs"
                      >
                        <div className="text-xs font-bold uppercase text-sky-700 mb-1">
                          {item.label}
                        </div>
                        <div className="font-medium text-base">{item.prompt}</div>
                      </button>
                    ))}
                  </div>
                </div>
              ) : (
                messages.map((msg, idx) => (
                  <div
                    key={msg.id}
                    className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
                  >
                    <div
                      className={`max-w-[90%] rounded-2xl px-5 py-4 ${
                        msg.role === "user"
                          ? "bg-sky-600 text-white"
                          : "bg-white border border-slate-200 text-slate-900 shadow-xs w-full"
                      }`}
                    >
                      <div className="whitespace-pre-wrap leading-relaxed text-base">
                        {msg.content
                          ? renderCleanMessageText(msg.content)
                          : isStreaming && idx === messages.length - 1
                          ? "Thinking..."
                          : ""}
                      </div>

                      {/* Citations */}
                      {msg.role === "assistant" && msg.citations && msg.citations.length > 0 && (
                        <div className="mt-4 pt-3 border-t border-slate-100 flex flex-wrap gap-2">
                          <span className="text-xs font-semibold text-slate-500 uppercase self-center mr-1">
                            From Your Document:
                          </span>
                          {msg.citations.map((cit, i) => (
                            <button
                              key={`${cit.document_id}-${cit.page_number}-${i}`}
                              type="button"
                              onClick={() => setCitationPanel(cit)}
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-sky-50 hover:bg-sky-100 text-sky-800 border border-sky-200 text-xs font-semibold"
                            >
                              <FileText className="w-3.5 h-3.5" />
                              [Page {cit.page_number}]
                            </button>
                          ))}
                        </div>
                      )}

                      {/* Action Bar */}
                      {msg.role === "assistant" && msg.content && (
                        <div className="mt-3 pt-2.5 border-t border-slate-100 flex flex-wrap items-center gap-2 text-xs text-slate-600">
                          <button
                            type="button"
                            onClick={() => speakText(msg.id, msg.content)}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg hover:bg-slate-100 font-semibold"
                          >
                            {speakingMsgId === msg.id ? (
                              <>
                                <Square className="w-3.5 h-3.5 text-red-600" /> Stop
                              </>
                            ) : (
                              <>
                                <Volume2 className="w-3.5 h-3.5" /> Listen
                              </>
                            )}
                          </button>
                          <button
                            type="button"
                            onClick={() => void navigator.clipboard?.writeText(msg.content)}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg hover:bg-slate-100 font-semibold"
                          >
                            <Copy className="w-3.5 h-3.5" /> Copy
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              const prevUser = [...messages.slice(0, idx)]
                                .reverse()
                                .find((m) => m.role === "user");
                              if (prevUser) void sendMessage(prevUser.content);
                            }}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg hover:bg-slate-100 font-semibold"
                          >
                            <RefreshCw className="w-3.5 h-3.5" /> Regenerate
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              const prevUser = [...messages.slice(0, idx)]
                                .reverse()
                                .find((m) => m.role === "user");
                              if (prevUser)
                                void sendMessage(`Explain this in simpler words: ${prevUser.content}`, "simple");
                            }}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg hover:bg-slate-100 font-semibold text-teal-700"
                          >
                            <Sparkles className="w-3.5 h-3.5" /> Explain Simpler
                          </button>
                        </div>
                      )}

                      {/* Follow-up Chips & Inline Upload CTA */}
                      {msg.role === "assistant" &&
                        ((msg.follow_up_chips && msg.follow_up_chips.length > 0) ||
                          msg.show_upload_cta) && (
                          <div className="mt-3 flex flex-wrap gap-2">
                            {msg.follow_up_chips?.map((chip) => (
                              <button
                                key={chip}
                                type="button"
                                onClick={() => {
                                  if (chip === "Sign in to continue") {
                                    router.push("/login");
                                  } else {
                                    void sendMessage(chip);
                                  }
                                }}
                                className={`px-3 py-1.5 rounded-full border text-xs font-semibold transition-colors ${
                                  chip === "Sign in to continue"
                                    ? "bg-sky-600 hover:bg-sky-700 text-white border-sky-600"
                                    : "bg-slate-100 hover:bg-sky-50 hover:text-sky-800 border-slate-200"
                                }`}
                              >
                                {chip}
                              </button>
                            ))}
                            {msg.show_upload_cta && (
                              <button
                                type="button"
                                onClick={() => fileInputRef.current?.click()}
                                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-sky-50 hover:bg-sky-100 text-sky-800 border border-sky-200 text-xs font-semibold transition-colors"
                              >
                                <Paperclip className="w-3.5 h-3.5" />
                                Upload Medical Report
                              </button>
                            )}
                          </div>
                        )}
                    </div>
                  </div>
                ))
              )}
              <div ref={bottomRef} />
            </div>
          </main>

          {/* Side-panel Citation Document Viewer */}
          {citationPanel && (
            <aside className="w-80 lg:w-96 bg-white border-l border-slate-200 p-5 overflow-y-auto shrink-0">
              <div className="flex items-center justify-between mb-4">
                <h2 className="font-bold text-slate-900">
                  Source: Page {citationPanel.page_number}
                </h2>
                <button
                  type="button"
                  onClick={() => setCitationPanel(null)}
                  className="p-1 rounded-lg hover:bg-slate-100"
                  aria-label="Close citation panel"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
              <p className="text-xs font-semibold text-slate-500 mb-2">
                {citationPanel.document_title}
              </p>
              <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 text-sm text-slate-800 whitespace-pre-wrap leading-relaxed">
                {citationPanel.excerpt}
              </div>
              <Link
                href={`/documents/${citationPanel.document_id}`}
                className="mt-4 inline-block text-sm font-semibold text-sky-700 hover:underline"
              >
                Open Full Side-by-Side Viewer →
              </Link>
            </aside>
          )}
        </div>

        {/* Bottom Composer */}
        <footer className="bg-white border-t border-slate-200 px-4 py-3">
          <div className="max-w-3xl mx-auto">
            {attachedDocs.length > 0 && (
              <div className="mb-2 flex flex-wrap gap-2">
                {attachedDocs.map((d) => (
                  <span
                    key={d.id}
                    className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-sky-50 border border-sky-200 text-sky-900 text-xs font-semibold"
                  >
                    <FileText className="w-3.5 h-3.5" />
                    {d.title}
                    <button
                      type="button"
                      onClick={() =>
                        setAttachedDocs((prev) => prev.filter((item) => item.id !== d.id))
                      }
                      aria-label={`Detach ${d.title}`}
                    >
                      <X className="w-3.5 h-3.5" />
                    </button>
                  </span>
                ))}
              </div>
            )}

            {(micError || uploadError) && (
              <div className="mb-2 px-3 py-2 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-xs flex items-center justify-between gap-3">
                <span>{micError || uploadError}</span>
                <div className="flex items-center gap-2 shrink-0">
                  {micError && (
                    <button
                      type="button"
                      onClick={() => void toggleListening()}
                      className="font-semibold text-sky-800 hover:underline"
                    >
                      Retry Mic
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => {
                      clearMicError();
                      setUploadError(null);
                    }}
                    aria-label="Dismiss error"
                    className="p-0.5 hover:bg-amber-100 rounded"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            )}

            <div className="flex items-end gap-2 bg-slate-50 border border-slate-300 rounded-2xl p-2 focus-within:border-sky-600">
              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,.jpg,.jpeg,.png,.webp,.docx,.txt"
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) void handleAttachFile(f);
                  e.target.value = "";
                }}
              />
              <button
                type="button"
                disabled={uploadingFile}
                onClick={() => fileInputRef.current?.click()}
                className="p-2.5 rounded-xl bg-white hover:bg-slate-100 border border-slate-200 text-slate-700 shrink-0"
                title="Attach medical or legal document"
                aria-label="Attach document"
              >
                {uploadingFile ? (
                  <RefreshCw className="w-5 h-5 animate-spin text-sky-600" />
                ) : (
                  <Paperclip className="w-5 h-5" />
                )}
              </button>

              <textarea
                rows={1}
                value={input}
                onChange={(e) => {
                  setInput(e.target.value);
                  if (micError) clearMicError();
                }}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    void sendMessage();
                  }
                }}
                placeholder={`Ask anything in ${getLanguageOption(language).nativeName} or attach a report...`}
                className="flex-1 bg-transparent resize-none px-2 py-2 text-base focus:outline-none max-h-36"
              />

              <button
                type="button"
                onClick={() => void toggleListening()}
                className={`p-2.5 rounded-xl shrink-0 transition-colors ${
                  isListening
                    ? "bg-red-600 text-white animate-pulse"
                    : "bg-white hover:bg-slate-100 border border-slate-200 text-slate-700"
                }`}
                title={isListening ? "Stop listening" : "Speak your question"}
                aria-label="Voice microphone"
              >
                {isListening ? <MicOff className="w-5 h-5" /> : <Mic className="w-5 h-5" />}
              </button>

              {isStreaming ? (
                <button
                  type="button"
                  onClick={() => abortRef.current?.abort()}
                  className="p-2.5 rounded-xl bg-slate-800 text-white shrink-0"
                  aria-label="Stop streaming"
                >
                  <Square className="w-5 h-5" />
                </button>
              ) : (
                <button
                  type="button"
                  disabled={!input.trim()}
                  onClick={() => void sendMessage()}
                  className="p-2.5 rounded-xl bg-sky-600 hover:bg-sky-700 disabled:opacity-40 text-white shrink-0"
                  aria-label="Send message"
                >
                  <Send className="w-5 h-5" />
                </button>
              )}
            </div>
            <p className="mt-2 text-center text-xs text-slate-500">
              For educational guidance only — please consult a qualified doctor for medical diagnosis or prescriptions.
            </p>
          </div>
        </footer>

        <VoiceControlsBar
          activeProvider={activeProvider}
          isListening={isListening}
          isSpeaking={isSpeaking}
          isPaused={isPaused}
          voiceGender={voiceGender}
          onVoiceGenderChange={setVoiceGender}
          speed={speed}
          onSpeedChange={setSpeed}
          autoSendCountdown={autoSendCountdown}
          onAutoSendCountdownChange={setAutoSendCountdown}
          countdownSeconds={countdownSeconds}
          onToggleListening={() => void toggleListening()}
          onTogglePauseResume={togglePauseResume}
          onStopSpeaking={stopSpeech}
          onRepeatLast={repeatLastReply}
        />
      </div>
    </div>
  );
}
