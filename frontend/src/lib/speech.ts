import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";
import type { ReplyLang } from "./types";

export interface LangOption { id: string; label: string; sub: string; rec: string; reply: ReplyLang; tts: string }
export const LANG_OPTIONS: LangOption[] = [
  { id: "en", label: "English", sub: "English", rec: "en-IN", reply: "en", tts: "en-IN" },
  { id: "hi", label: "हिन्दी", sub: "Hindi", rec: "hi-IN", reply: "hi", tts: "hi-IN" },
  { id: "te", label: "తెలుగు", sub: "Telugu", rec: "te-IN", reply: "te", tts: "te-IN" },
  { id: "hinglish", label: "Hinglish", sub: "Hindi + English", rec: "en-IN", reply: "hinglish", tts: "hi-IN" },
  { id: "tanglish", label: "Tanglish", sub: "Telugu + English", rec: "en-IN", reply: "tanglish", tts: "te-IN" },
];
export const optionFor = (id: string) => LANG_OPTIONS.find((o) => o.id === id) ?? LANG_OPTIONS[0];

const SR: any = typeof window !== "undefined" ? (window.SpeechRecognition || window.webkitSpeechRecognition) : null;
export const browserSpeechSupported = !!SR;
export const cloudRecordingSupported = typeof window !== "undefined" && !!(navigator.mediaDevices?.getUserMedia) && typeof MediaRecorder !== "undefined";
export const ttsSupported = typeof window !== "undefined" && "speechSynthesis" in window;

// ───────────── spoken replies ─────────────
// Rule: Telugu/Hindi text is NEVER read with an English voice. We use (1) a matching voice on this device,
// else (2) a Telugu/Hindi MP3 from the server (edge-tts / gTTS, no key needed), else (3) stay silent and say so.

const NAME: Record<string, string> = { "te-IN": "Telugu", "hi-IN": "Hindi", "en-IN": "English" };
export interface SpeechEngine { kind: "device" | "server" | "none"; lang: string; label: string; voiceName?: string }

let voicesReady: Promise<SpeechSynthesisVoice[]> | null = null;
/** getVoices() is empty until the browser fires `voiceschanged` (Chrome loads them lazily), so wait for it. */
export function loadVoices(timeoutMs = 2000): Promise<SpeechSynthesisVoice[]> {
  if (!ttsSupported) return Promise.resolve([]);
  const now = speechSynthesis.getVoices();
  if (now.length) return Promise.resolve(now);
  if (!voicesReady) {
    voicesReady = new Promise((resolve) => {
      let done = false;
      const finish = () => { if (done) return; done = true; speechSynthesis.removeEventListener?.("voiceschanged", finish); resolve(speechSynthesis.getVoices()); };
      speechSynthesis.addEventListener?.("voiceschanged", finish);
      setTimeout(finish, timeoutMs);
    }).then((v) => { if (!(v as SpeechSynthesisVoice[]).length) voicesReady = null; return v as SpeechSynthesisVoice[]; });
  }
  return voicesReady;
}

const norm = (l: string) => l.replace("_", "-").toLowerCase();
export function pickVoice(voices: SpeechSynthesisVoice[], lang: string): SpeechSynthesisVoice | null {
  const want = norm(lang), base = want.slice(0, 2);
  const score = (v: SpeechSynthesisVoice) => (norm(v.lang) === want ? 100 : 0) + (/natural|online|neural/i.test(v.name) ? 20 : 0) + (/google/i.test(v.name) ? 10 : 0) + (v.localService ? 0 : 2);
  const hits = voices.filter((v) => norm(v.lang) === want || norm(v.lang).startsWith(base + "-") || norm(v.lang) === base);
  return hits.sort((a, b) => score(b) - score(a))[0] ?? null;
}

/** Which engine would speak this language right now? (used for the status line, and by speak()). */
export async function resolveEngine(lang: string, serverTts: boolean): Promise<SpeechEngine & { voice?: SpeechSynthesisVoice }> {
  const nm = NAME[lang] ?? lang;
  const voices = await loadVoices();
  const v = pickVoice(voices, lang);
  if (v) return { kind: "device", lang, label: `${nm} voice (${lang})`, voiceName: v.name, voice: v };
  if (lang.startsWith("en")) return ttsSupported ? { kind: "device", lang, label: "Device voice (English)" } : { kind: "none", lang, label: "Spoken replies unavailable in this browser" };
  if (serverTts) return { kind: "server", lang, label: `${nm} server voice (${lang})` };
  return { kind: "none", lang, label: `No ${nm} voice available, replies shown as text` };
}

let audioEl: HTMLAudioElement | null = null;
const mp3Cache = new Map<string, string>();
export const stopSpeaking = () => {
  try { speechSynthesis.cancel(); } catch { /* ignore */ }
  try { if (audioEl) { audioEl.pause(); audioEl.src = ""; audioEl = null; } } catch { /* ignore */ }
};
let speakToken = 0;

export async function speak(text: string, lang: string, rate = 1, onEnd?: () => void, opts: { serverTts?: boolean; onEngine?: (e: SpeechEngine) => void } = {}) {
  const token = ++speakToken;
  const end = () => { if (token === speakToken) onEnd?.(); };
  try {
    if (!text) { end(); return; }
    stopSpeaking();
    const eng = await resolveEngine(lang, !!opts.serverTts);
    if (token !== speakToken) return; // a newer reply replaced this one
    opts.onEngine?.(eng);
    if (eng.kind === "device") {
      if (!ttsSupported) { end(); return; }
      const u = new SpeechSynthesisUtterance(text);
      u.lang = eng.voice?.lang || lang; u.rate = rate; if (eng.voice) u.voice = eng.voice;
      u.onend = end; u.onerror = end;
      speechSynthesis.speak(u);
      return;
    }
    if (eng.kind === "server") {
      const key = `${lang}|${rate}|${text}`;
      let url = mp3Cache.get(key);
      if (!url) {
        const blob = await api.tts(text, lang, rate);
        url = URL.createObjectURL(blob);
        mp3Cache.set(key, url);
        if (mp3Cache.size > 30) { const first = mp3Cache.keys().next().value as string; URL.revokeObjectURL(mp3Cache.get(first)!); mp3Cache.delete(first); }
      }
      if (token !== speakToken) return;
      const a = new Audio(url); audioEl = a; a.onended = end; a.onerror = end;
      await a.play();
      return;
    }
    end(); // "none": don't mispronounce Telugu/Hindi with an English voice
  } catch {
    opts.onEngine?.({ kind: "none", lang, label: `${NAME[lang] ?? lang} voice couldn't play, reply shown as text` });
    end(); /* speech output is a nicety, never fatal */
  }
}

type Mode = "browser" | "cloud";
interface Opts { lang: string; mode: Mode; onFinal: (text: string) => void; onError: (msg: string) => void }

/** Speech-to-text: the browser's recognizer, or (when the server has a Whisper key) a recorded clip sent to /api/voice/transcribe. */
export function useListener({ lang, mode, onFinal, onError }: Opts) {
  const [listening, setListening] = useState(false);
  const [interim, setInterim] = useState("");
  const [busy, setBusy] = useState(false);
  const rec = useRef<any>(null);
  const media = useRef<{ r: MediaRecorder; stream: MediaStream; chunks: Blob[] } | null>(null);
  const cbs = useRef({ onFinal, onError }); cbs.current = { onFinal, onError };
  const gotResult = useRef(false);

  const supported = mode === "cloud" ? cloudRecordingSupported : browserSpeechSupported;

  const stop = useCallback(() => {
    try { rec.current?.stop(); } catch { /* ignore */ }
    if (media.current && media.current.r.state !== "inactive") media.current.r.stop();
    setListening(false);
  }, []);
  useEffect(() => () => { try { rec.current?.abort(); } catch { /* ignore */ } media.current?.stream.getTracks().forEach((t) => t.stop()); }, []);

  const start = useCallback(async () => {
    stopSpeaking(); setInterim("");
    if (mode === "cloud") {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        const r = new MediaRecorder(stream); const chunks: Blob[] = [];
        r.ondataavailable = (e) => e.data.size && chunks.push(e.data);
        r.onstop = async () => {
          stream.getTracks().forEach((t) => t.stop()); media.current = null; setListening(false);
          if (!chunks.length) return;
          setBusy(true);
          try { const { text } = await api.transcribe(new Blob(chunks, { type: r.mimeType || "audio/webm" }), lang.slice(0, 2)); text.trim() ? cbs.current.onFinal(text.trim()) : cbs.current.onError("I couldn't hear anything. Please try again or type."); }
          catch (e: any) { cbs.current.onError(e?.message || "Transcription failed. Please type instead."); }
          finally { setBusy(false); }
        };
        media.current = { r, stream, chunks }; r.start(); setListening(true);
        setTimeout(() => { if (media.current?.r === r && r.state === "recording") r.stop(); }, 20000);
      } catch { cbs.current.onError("Microphone access was blocked. Allow the microphone in your browser, or type instead."); }
      return;
    }
    if (!SR) { cbs.current.onError("This browser can't do speech recognition. Type your request instead — or open BoltaLedger in Chrome or Edge."); return; }
    const r = new SR(); r.lang = lang; r.interimResults = true; r.continuous = false; r.maxAlternatives = 1;
    gotResult.current = false;
    r.onresult = (e: any) => {
      let finalText = "", partial = "";
      for (let i = e.resultIndex; i < e.results.length; i++) { const t = e.results[i][0].transcript; e.results[i].isFinal ? (finalText += t) : (partial += t); }
      if (partial) setInterim(partial);
      if (finalText.trim()) { gotResult.current = true; setInterim(""); cbs.current.onFinal(finalText.trim()); }
    };
    r.onerror = (e: any) => {
      const m: Record<string, string> = {
        "not-allowed": "Microphone access was blocked. Allow the microphone in your browser settings, or type instead.",
        "service-not-allowed": "Speech recognition isn't allowed here. Type your request instead.",
        "no-speech": "I didn't hear anything. Tap the mic and try again.",
        "audio-capture": "No microphone was found. Connect one, or type instead.",
        "network": "Speech recognition needs an internet connection. Type your request instead.",
        "language-not-supported": "This browser doesn't support that language for speech. Try English or type instead.",
      };
      if (e.error !== "aborted") cbs.current.onError(m[e.error] || "Speech recognition stopped unexpectedly. Please try again or type.");
    };
    r.onend = () => { setListening(false); setInterim(""); };
    try { r.start(); rec.current = r; setListening(true); } catch { cbs.current.onError("Couldn't start the microphone. Please try again."); }
  }, [lang, mode]);

  return { supported, listening, interim, busy, start, stop };
}

/** Drives the waveform from the real microphone level while `active`. Returns true once live audio is flowing
 *  (otherwise the UI keeps its CSS animation, e.g. when the mic can't be opened twice). */
export function useMicMeter(active: boolean, bars: { current: HTMLElement | null }) {
  const [live, setLive] = useState(false);
  useEffect(() => {
    if (!active || !navigator.mediaDevices?.getUserMedia) { setLive(false); return; }
    let stopped = false; let raf = 0; let stream: MediaStream | null = null; let ctx: AudioContext | null = null;
    (async () => {
      try {
        stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        if (stopped) { stream.getTracks().forEach((t) => t.stop()); return; }
        const AC = window.AudioContext || (window as any).webkitAudioContext; ctx = new AC();
        const an = ctx.createAnalyser(); an.fftSize = 128; an.smoothingTimeConstant = 0.6; ctx.createMediaStreamSource(stream).connect(an);
        const data = new Uint8Array(an.frequencyBinCount); setLive(true);
        const tick = () => {
          an.getByteFrequencyData(data); const kids = bars.current?.children;
          if (kids) for (let i = 0; i < kids.length; i++) {
            const center = 1 - Math.abs(i - (kids.length - 1) / 2) / (kids.length / 2); // taller in the middle
            const v = data[Math.min(data.length - 1, 1 + Math.floor((i / kids.length) * data.length * 0.7))] / 255;
            (kids[i] as HTMLElement).style.transform = `scaleY(${(0.1 + v * (0.6 + center * 0.5)).toFixed(3)})`;
          }
          raf = requestAnimationFrame(tick);
        };
        tick();
      } catch { setLive(false); }
    })();
    return () => { stopped = true; cancelAnimationFrame(raf); stream?.getTracks().forEach((t) => t.stop()); ctx?.close().catch(() => {}); setLive(false); };
  }, [active]); // eslint-disable-line
  return live;
}
