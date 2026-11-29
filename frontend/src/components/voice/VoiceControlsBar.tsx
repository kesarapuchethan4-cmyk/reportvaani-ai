"use client";

import { VoiceGender } from "@/hooks/useVoiceAssistant";
import { Mic, MicOff, Pause, Play, RotateCcw, Square } from "lucide-react";

interface VoiceControlsBarProps {
  activeProvider: string;
  isListening: boolean;
  isSpeaking: boolean;
  isPaused: boolean;
  voiceGender: VoiceGender;
  onVoiceGenderChange: (g: VoiceGender) => void;
  speed: number;
  onSpeedChange: (s: number) => void;
  autoSendCountdown: boolean;
  onAutoSendCountdownChange: (v: boolean) => void;
  countdownSeconds: number | null;
  onToggleListening: () => void;
  onTogglePauseResume: () => void;
  onStopSpeaking: () => void;
  onRepeatLast: () => void;
}

export function VoiceControlsBar({
  activeProvider,
  isListening,
  isSpeaking,
  isPaused,
  voiceGender,
  onVoiceGenderChange,
  speed,
  onSpeedChange,
  autoSendCountdown,
  onAutoSendCountdownChange,
  countdownSeconds,
  onToggleListening,
  onTogglePauseResume,
  onStopSpeaking,
  onRepeatLast,
}: VoiceControlsBarProps) {
  return (
    <div className="bg-slate-50 border-t border-slate-200 px-4 py-2">
      <div className="max-w-3xl mx-auto flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={onToggleListening}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg font-semibold border transition-colors ${
              isListening
                ? "bg-red-600 text-white border-red-600 animate-pulse"
                : "bg-white hover:bg-slate-100 text-slate-800 border-slate-300"
            }`}
          >
            {isListening ? <MicOff className="w-3.5 h-3.5" /> : <Mic className="w-3.5 h-3.5 text-sky-700" />}
            {isListening ? "Stop Listening" : "Voice Input"}
          </button>

          {isSpeaking && (
            <>
              <button
                type="button"
                onClick={onTogglePauseResume}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-white hover:bg-slate-100 border border-slate-300 font-semibold text-slate-800"
              >
                {isPaused ? <Play className="w-3.5 h-3.5" /> : <Pause className="w-3.5 h-3.5" />}
                {isPaused ? "Resume" : "Pause"}
              </button>
              <button
                type="button"
                onClick={onStopSpeaking}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-red-50 hover:bg-red-100 border border-red-200 font-semibold text-red-700"
              >
                <Square className="w-3.5 h-3.5" /> Stop
              </button>
            </>
          )}

          <button
            type="button"
            onClick={onRepeatLast}
            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-white hover:bg-slate-100 border border-slate-300 font-semibold text-slate-700"
          >
            <RotateCcw className="w-3.5 h-3.5" /> Repeat
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Voice Gender"
            value={voiceGender}
            onChange={(e) => onVoiceGenderChange(e.target.value as VoiceGender)}
            className="rounded-lg border border-slate-300 bg-white px-2 py-1 font-semibold text-slate-700"
          >
            <option value="female">Female Voice</option>
            <option value="male">Male Voice</option>
          </select>

          <select
            aria-label="Voice Playback Speed"
            value={speed}
            onChange={(e) => onSpeedChange(Number(e.target.value))}
            className="rounded-lg border border-slate-300 bg-white px-2 py-1 font-semibold text-slate-700"
          >
            <option value={0.75}>0.75x Slow</option>
            <option value={1}>1.0x Normal</option>
            <option value={1.25}>1.25x Fast</option>
          </select>

          <label className="inline-flex items-center gap-1.5 text-slate-700 font-medium cursor-pointer">
            <input
              type="checkbox"
              checked={autoSendCountdown}
              onChange={(e) => onAutoSendCountdownChange(e.target.checked)}
              className="accent-sky-600"
            />
            Auto-Send
          </label>

          {countdownSeconds !== null && (
            <span className="px-2 py-0.5 rounded bg-sky-100 text-sky-800 font-bold">
              Sending in {countdownSeconds.toFixed(1)}s...
            </span>
          )}

          <span className="text-slate-400 hidden sm:inline">
            ({activeProvider.replaceAll("_", " ")})
          </span>
        </div>
      </div>
    </div>
  );
}
