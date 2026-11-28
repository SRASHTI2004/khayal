/**
 * Web Speech API (hi-IN / en-IN) + Web Audio gentle chime for Khayal.
 */

interface SpeechRecognitionResultLike {
  transcript: string;
  confidence: number;
}

interface SpeechRecognitionEventLike {
  results: ArrayLike<ArrayLike<SpeechRecognitionResultLike> & { isFinal: boolean }>;
}

interface SpeechRecognitionInstance {
  lang: string;
  interimResults: boolean;
  maxAlternatives: number;
  continuous: boolean;
  onresult: ((ev: SpeechRecognitionEventLike) => void) | null;
  onerror: ((ev: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

export function isSpeechRecognitionSupported(): boolean {
  const w = window as unknown as Record<string, unknown>;
  return Boolean(w.SpeechRecognition || w.webkitSpeechRecognition);
}

export function playGentleChime(): void {
  try {
    const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const notes = [523.25, 659.25, 783.99];
    const now = ctx.currentTime;
    notes.forEach((freq, idx) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "sine";
      osc.frequency.setValueAtTime(freq, now + idx * 0.22);
      gain.gain.setValueAtTime(0.001, now + idx * 0.22);
      gain.gain.exponentialRampToValueAtTime(0.16, now + idx * 0.22 + 0.05);
      gain.gain.exponentialRampToValueAtTime(0.001, now + idx * 0.22 + 0.55);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now + idx * 0.22);
      osc.stop(now + idx * 0.22 + 0.6);
    });
  } catch {
    // Ignore audio context errors when browser blocks autoplay before interaction
  }
}

export function speakText(
  text: string,
  lang: string = "hi",
  options?: { louder?: boolean }
): void {
  if (!("speechSynthesis" in window) || !text.trim()) return;
  try {
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    const targetLang = lang === "en" ? "en-IN" : "hi-IN";
    utter.lang = targetLang;
    utter.volume = options?.louder ? 1.0 : 0.9;
    utter.rate = options?.louder ? 0.86 : 0.92;
    utter.pitch = 1.0;

    const voices = window.speechSynthesis.getVoices();
    const match =
      voices.find((v) => v.lang.toLowerCase().startsWith(targetLang.toLowerCase())) ||
      voices.find((v) => v.lang.toLowerCase().startsWith(lang === "en" ? "en" : "hi"));
    if (match) utter.voice = match;
    window.speechSynthesis.speak(utter);
  } catch {
    // Gracefully skip if synthesis is unavailable
  }
}

export function startVoiceCapture(
  preferredLanguage: "hi" | "en" | "hinglish",
  onSuccess: (transcript: string, confidence: number) => void,
  onError: (reason: string) => void,
  onInterim?: (transcript: string) => void
): () => void {
  const w = window as unknown as {
    SpeechRecognition?: new () => SpeechRecognitionInstance;
    webkitSpeechRecognition?: new () => SpeechRecognitionInstance;
  };
  const Ctor = w.SpeechRecognition || w.webkitSpeechRecognition;
  if (!Ctor) {
    onError("not_supported");
    return () => {};
  }
  const recognition = new Ctor();
  recognition.lang = preferredLanguage === "en" ? "en-IN" : "hi-IN";
  recognition.interimResults = Boolean(onInterim);
  recognition.maxAlternatives = 1;
  recognition.continuous = false;

  let handled = false;
  recognition.onresult = (event) => {
    if (handled) return;
    if (event.results[0]?.isFinal === false) {
      onInterim?.(event.results[0][0]?.transcript || "");
      return;
    }
    handled = true;
    const alt = event.results?.[0]?.[0];
    const transcript = alt?.transcript || "";
    const confidence = typeof alt?.confidence === "number" && alt.confidence > 0 ? alt.confidence : 0.85;
    onSuccess(transcript, confidence);
  };
  recognition.onerror = (ev) => {
    if (!handled) {
      handled = true;
      onError(ev.error || "audio_error");
    }
  };
  recognition.onend = () => {
    if (!handled) {
      handled = true;
      onError("no_speech");
    }
  };
  try { recognition.start(); } catch { handled = true; onError("audio_error"); }
  return () => {
    try {
      recognition.stop();
    } catch {
      // ignore
    }
  };
}
