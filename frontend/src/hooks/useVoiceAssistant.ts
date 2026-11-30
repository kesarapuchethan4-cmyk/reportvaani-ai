"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { API_BASE_URL, getValidAccessToken } from "@/lib/auth";
import { LanguageCode, getLanguageOption } from "@/lib/languages";

export type VoiceGender = "female" | "male";

interface UseVoiceAssistantOptions {
  language: LanguageCode;
  onTranscript: (text: string) => void;
  onAutoSend?: (text: string) => void;
}

export function useVoiceAssistant({
  language,
  onTranscript,
  onAutoSend,
}: UseVoiceAssistantOptions) {
  const [asrConfigured, setAsrConfigured] = useState(false);
  const [asrProvider, setAsrProvider] = useState<string>("web_speech_fallback");
  const [activeProvider, setActiveProvider] = useState<string>("edge_tts");
  const [isListening, setIsListening] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [isPaused, setIsPaused] = useState(false);
  const [speakingMsgId, setSpeakingMsgId] = useState<string | null>(null);
  const [voiceGender, setVoiceGender] = useState<VoiceGender>("female");
  const [speed, setSpeed] = useState<number>(1.0);
  const [autoSendCountdown, setAutoSendCountdown] = useState<boolean>(false);
  const [countdownSeconds, setCountdownSeconds] = useState<number | null>(null);
  const [micError, setMicError] = useState<string | null>(null);

  const lastSpokenTextRef = useRef<string>("");
  const lastSpokenIdRef = useRef<string>("last");
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const sttInFlightRef = useRef<boolean>(false);
  const recognitionRef = useRef<unknown>(null);
  const recognitionFailedRef = useRef<boolean>(false);
  const sentenceQueueRef = useRef<string[]>([]);
  const countdownTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const stopMediaTracks = useCallback(() => {
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach((t) => {
        try {
          t.stop();
        } catch {
          // Ignore track stop errors
        }
      });
      mediaStreamRef.current = null;
    }
  }, []);

  useEffect(() => {
    async function checkVoiceStatus() {
      try {
        const res = await fetch(`${API_BASE_URL}/api/v1/voice/status`);
        if (res.ok) {
          const data = await res.json();
          setAsrConfigured(Boolean(data.asr_configured));
          setAsrProvider(data.asr_provider || "web_speech_fallback");
          setActiveProvider(data.tts_provider || data.active_provider || "edge_tts");
        }
      } catch {
        setAsrConfigured(false);
        setAsrProvider("web_speech_fallback");
        setActiveProvider("web_speech_fallback");
      }
    }
    void checkVoiceStatus();
    return () => {
      stopMediaTracks();
    };
  }, [stopMediaTracks]);

  const clearCountdown = useCallback(() => {
    if (countdownTimerRef.current) {
      clearInterval(countdownTimerRef.current);
      countdownTimerRef.current = null;
    }
    setCountdownSeconds(null);
  }, []);

  const stopSpeaking = useCallback(() => {
    sentenceQueueRef.current = [];
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
      audioRef.current = null;
    }
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    setIsSpeaking(false);
    setIsPaused(false);
    setSpeakingMsgId(null);
  }, []);

  const speakWithWebSpeech = useCallback(
    (text: string, msgId: string) => {
      if (typeof window === "undefined" || !("speechSynthesis" in window)) {
        setMicError("Text-to-speech is not supported in this browser.");
        return;
      }
      const clean = text
        .replace(/```[\s\S]*?```/g, " ")
        .replace(/`([^`]*)`/g, "$1")
        .replace(/^#{1,6}\s+/gm, "")
        .replace(/\*\*([^*]+)\*\*/g, "$1")
        .replace(/\*([^*]+)\*/g, "$1")
        .replace(/^\s*[-*•]\s+/gm, "")
        .replace(/[#*`]/g, "")
        .replace(/\[Page\s+(\d+)\]/g, "Page $1")
        .replace(/\s{2,}/g, " ")
        .trim();
      const utterance = new SpeechSynthesisUtterance(clean);
      const targetLocale = getLanguageOption(language).speechLocale;
      utterance.lang = targetLocale;
      const voices = window.speechSynthesis.getVoices();
      const matchedVoice =
        voices.find((v) => v.lang.toLowerCase() === targetLocale.toLowerCase()) ||
        voices.find((v) => v.lang.toLowerCase().startsWith(language.toLowerCase()));
      if (matchedVoice) {
        utterance.voice = matchedVoice;
      }
      utterance.rate = speed;
      utterance.onend = () => {
        if (sentenceQueueRef.current.length > 0) {
          const next = sentenceQueueRef.current.shift()!;
          speakWithWebSpeech(next, msgId);
        } else {
          setIsSpeaking(false);
          setIsPaused(false);
          setSpeakingMsgId(null);
        }
      };
      utterance.onerror = () => {
        setIsSpeaking(false);
        setIsPaused(false);
        setSpeakingMsgId(null);
      };
      setIsSpeaking(true);
      setIsPaused(false);
      setSpeakingMsgId(msgId);
      window.speechSynthesis.speak(utterance);
    },
    [language, speed]
  );

  const speakText = useCallback(
    async (msgId: string, text: string) => {
      if (speakingMsgId === msgId && isSpeaking) {
        stopSpeaking();
        return;
      }
      stopSpeaking();
      lastSpokenTextRef.current = text;
      lastSpokenIdRef.current = msgId;

      const token = await getValidAccessToken();
      try {
        const headers: Record<string, string> = { "Content-Type": "application/json" };
        if (token) {
          headers["Authorization"] = `Bearer ${token}`;
        }
        const res = await fetch(`${API_BASE_URL}/api/v1/tts`, {
          method: "POST",
          headers,
          body: JSON.stringify({
            text,
            language_code: language,
            voice_gender: voiceGender,
            speed,
          }),
        });
        if (res.ok) {
          const data = await res.json();
          if (data.audio_base64) {
            const audio = new Audio(`data:${data.mime_type || "audio/mpeg"};base64,${data.audio_base64}`);
            audio.playbackRate = speed;
            audioRef.current = audio;
            setIsSpeaking(true);
            setIsPaused(false);
            setSpeakingMsgId(msgId);
            audio.onended = () => {
              setIsSpeaking(false);
              setIsPaused(false);
              setSpeakingMsgId(null);
            };
            audio.onerror = () => {
              setIsSpeaking(false);
              setIsPaused(false);
              setSpeakingMsgId(null);
            };
            await audio.play();
            return;
          }
        }
      } catch {
        // Fallback to Web Speech API only if offline
      }

      speakWithWebSpeech(text, msgId);
    },
    [isSpeaking, language, speakingMsgId, speakWithWebSpeech, speed, stopSpeaking, voiceGender]
  );

  const enqueueSentence = useCallback(
    (sentence: string, msgId: string) => {
      const clean = sentence.trim();
      if (!clean) return;
      lastSpokenTextRef.current = `${lastSpokenTextRef.current} ${clean}`.trim();
      lastSpokenIdRef.current = msgId;
      if (!isSpeaking) {
        speakWithWebSpeech(clean, msgId);
      } else {
        sentenceQueueRef.current.push(clean);
      }
    },
    [isSpeaking, speakWithWebSpeech]
  );

  const togglePauseResume = useCallback(() => {
    if (audioRef.current) {
      if (audioRef.current.paused) {
        void audioRef.current.play();
        setIsPaused(false);
      } else {
        audioRef.current.pause();
        setIsPaused(true);
      }
      return;
    }
    if (typeof window !== "undefined" && "speechSynthesis" in window && isSpeaking) {
      if (isPaused) {
        window.speechSynthesis.resume();
        setIsPaused(false);
      } else {
        window.speechSynthesis.pause();
        setIsPaused(true);
      }
    }
  }, [isPaused, isSpeaking]);

  const repeatLastReply = useCallback(() => {
    if (lastSpokenTextRef.current) {
      void speakText(lastSpokenIdRef.current, lastSpokenTextRef.current);
    }
  }, [speakText]);

  const triggerTranscriptWithOptionalAutoSend = useCallback(
    (transcript: string) => {
      onTranscript(transcript);
      if (autoSendCountdown && onAutoSend && transcript.trim()) {
        clearCountdown();
        let remaining = 1.5;
        setCountdownSeconds(remaining);
        countdownTimerRef.current = setInterval(() => {
          remaining = Math.max(0, remaining - 0.5);
          setCountdownSeconds(remaining);
          if (remaining <= 0) {
            clearCountdown();
            onAutoSend(transcript);
          }
        }, 500);
      }
    },
    [autoSendCountdown, clearCountdown, onAutoSend, onTranscript]
  );

  const toggleListening = useCallback(async () => {
    // Immediate interruption of AI speech when mic is clicked
    stopSpeaking();
    clearCountdown();
    setMicError(null);

    if (isListening) {
      if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
        mediaRecorderRef.current.stop();
      } else {
        stopMediaTracks();
      }
      const rec = recognitionRef.current as { stop?: () => void } | null;
      rec?.stop?.();
      setIsListening(false);
      return;
    }

    const token = await getValidAccessToken();

    // Server STT path ONLY when server ASR is genuinely configured and user is signed in
    if (asrConfigured && token) {
      if (sttInFlightRef.current) {
        setMicError("Still processing previous recording. Please wait a moment.");
        return;
      }
      if (typeof navigator === "undefined" || !navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
        setMicError("Microphone recording is not supported in this browser.");
        return;
      }

      let stream: MediaStream | null = null;
      try {
        stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        mediaStreamRef.current = stream;
        const recorder = new MediaRecorder(stream);
        const chunks: BlobPart[] = [];

        recorder.ondataavailable = (ev) => {
          if (ev.data.size > 0) chunks.push(ev.data);
        };

        recorder.onerror = () => {
          stopMediaTracks();
          setIsListening(false);
          setMicError("Audio recording failed. Please check your microphone and try again.");
        };

        recorder.onstop = async () => {
          stopMediaTracks();
          setIsListening(false);
          const blob = new Blob(chunks, { type: recorder.mimeType || "audio/webm" });
          if (blob.size === 0) {
            setMicError("No audio was recorded. Please speak clearly and try again.");
            return;
          }
          if (sttInFlightRef.current) return;
          sttInFlightRef.current = true;

          const controller = new AbortController();
          const timeoutId = setTimeout(() => controller.abort(), 20000);
          try {
            const fd = new FormData();
            fd.append("file", blob, "recording.webm");
            fd.append("language_code", language);
            const res = await fetch(`${API_BASE_URL}/api/v1/voice/stt`, {
              method: "POST",
              headers: { Authorization: `Bearer ${token}` },
              body: fd,
              signal: controller.signal,
            });
            if (!res.ok) {
              const errData = await res.json().catch(() => ({}));
              throw new Error(errData.detail || `Speech transcription failed (HTTP ${res.status}).`);
            }
            const data = await res.json();
            if (data.transcript && String(data.transcript).trim()) {
              triggerTranscriptWithOptionalAutoSend(String(data.transcript));
            } else {
              setMicError("Could not recognize speech from that recording. Please try again.");
            }
          } catch (err) {
            const name = (err as { name?: string }).name;
            if (name === "AbortError") {
              setMicError("Speech transcription timed out. Please try a shorter recording.");
            } else {
              setMicError(err instanceof Error ? err.message : "Speech transcription failed.");
            }
          } finally {
            clearTimeout(timeoutId);
            sttInFlightRef.current = false;
          }
        };

        mediaRecorderRef.current = recorder;
        setIsListening(true);
        recorder.start();
        return;
      } catch (err) {
        stopMediaTracks();
        setIsListening(false);
        const name = (err as { name?: string }).name;
        if (name === "NotAllowedError" || name === "PermissionDeniedError") {
          setMicError("Microphone permission was denied. Please allow microphone access in your browser.");
        } else if (name === "NotFoundError") {
          setMicError("No microphone hardware was found on this device.");
        } else {
          setMicError("Could not access microphone. Please check permissions and try again.");
        }
        return;
      }
    }

    // Client Web Speech API path when server ASR is not configured
    const win = window as unknown as {
      SpeechRecognition?: new () => Record<string, unknown>;
      webkitSpeechRecognition?: new () => Record<string, unknown>;
    };
    const SpeechRec = win.SpeechRecognition || win.webkitSpeechRecognition;
    if (!SpeechRec) {
      setMicError("Browser voice input is not supported in this browser. Please use Chrome or Edge, or type your question.");
      return;
    }

    try {
      const recognition = new SpeechRec() as {
        lang: string;
        interimResults: boolean;
        continuous: boolean;
        onresult: ((ev: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
        onerror: ((ev: { error: string }) => void) | null;
        onend: (() => void) | null;
        start: () => void;
        stop: () => void;
        abort: () => void;
      };
      recognition.lang = getLanguageOption(language).speechLocale;
      recognition.interimResults = true;
      recognition.continuous = false;
      recognitionFailedRef.current = false;
      let latestTranscript = "";
      recognition.onresult = (event) => {
        let t = "";
        for (let i = 0; i < event.results.length; i++) {
          t += event.results[i][0].transcript;
        }
        latestTranscript = t;
        onTranscript(t);
      };
      recognition.onerror = (event) => {
        recognitionFailedRef.current = true;
        setIsListening(false);
        recognitionRef.current = null;
        try {
          recognition.abort();
        } catch {
          // Ignore abort errors
        }
        if (event.error === "not-allowed" || event.error === "service-not-allowed") {
          setMicError("Microphone permission was denied. Please allow microphone access, or type your question.");
        } else if (event.error === "network") {
          setMicError(
            "Browser voice recognition network error. Browser speech recognition requires a supported browser (Chrome/Edge) and an active internet connection. Please retry or type your question."
          );
        } else if (event.error === "audio-capture") {
          setMicError("No microphone was detected. Please connect a microphone or type your question.");
        } else if (event.error === "no-speech") {
          setMicError("No speech detected. Please speak clearly and try again.");
        } else {
          setMicError(`Voice recognition error (${event.error}). Please retry or type your question.`);
        }
      };
      recognition.onend = () => {
        setIsListening(false);
        recognitionRef.current = null;
        if (!recognitionFailedRef.current && latestTranscript.trim()) {
          triggerTranscriptWithOptionalAutoSend(latestTranscript);
        }
      };
      recognitionRef.current = recognition;
      setIsListening(true);
      recognition.start();
    } catch {
      recognitionRef.current = null;
      setIsListening(false);
      setMicError("Could not start browser speech recognition. Please retry or type your question.");
    }
  }, [
    asrConfigured,
    clearCountdown,
    isListening,
    language,
    onTranscript,
    stopMediaTracks,
    stopSpeaking,
    triggerTranscriptWithOptionalAutoSend,
  ]);

  return {
    activeProvider,
    asrProvider,
    asrConfigured,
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
    clearCountdown,
    micError,
    clearMicError: () => setMicError(null),
    toggleListening,
    speakText,
    enqueueSentence,
    togglePauseResume,
    stopSpeaking,
    repeatLastReply,
  };
}
