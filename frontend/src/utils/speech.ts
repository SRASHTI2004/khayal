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
  onstart: (() => void) | null;
  abort?: () => void;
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

export function playGentleChime(): () => void {
  try {
    const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    if (!AudioCtx) return () => {};
    const ctx = new AudioCtx();
    const notes = [523.25, 659.25, 783.99];
    const now = ctx.currentTime;
    const oscillators = notes.map((freq, idx) => {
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
      return osc;
    });
    let closed = false;
    const stop = () => {
      if (closed) return;
      closed = true;
      void ctx.close().catch(() => {});
    };
    oscillators[oscillators.length - 1].onended = stop;
    return stop;
  } catch {
    return () => {};
  }
}

export function speakText(
  text: string,
  lang = "hi",
  options?: { louder?: boolean; onStart?: () => void; onEnd?: () => void }
): () => void {
  const synthesis = window.speechSynthesis;
  if (!synthesis || !text.trim()) {
    options?.onEnd?.();
    return () => {};
  }

  let active = true;
  let timer = 0;
  const finish = () => {
    if (!active) return;
    active = false;
    window.clearTimeout(timer);
    synthesis.removeEventListener("voiceschanged", begin);
    options?.onEnd?.();
  };
  function begin() {
    if (!active) return;
    window.clearTimeout(timer);
    synthesis.removeEventListener("voiceschanged", begin);
    try {
      const speech = new SpeechSynthesisUtterance(text);
      const locale = lang === "en" ? "en-IN" : "hi-IN";
      const voices = synthesis.getVoices();
      speech.voice = voices.find(v => v.lang.toLowerCase() === locale.toLowerCase() && v.localService)
        ?? voices.find(v => v.lang.toLowerCase() === locale.toLowerCase())
        ?? voices.find(v => v.lang.toLowerCase().startsWith(lang === "en" ? "en" : "hi"))
        ?? null;
      speech.lang = locale;
      speech.rate = options?.louder ? 0.83 : 0.88;
      speech.volume = options?.louder ? 1 : 0.9;
      const timeout = () => { finish(); synthesis.cancel(); };
      speech.onstart = () => {
        if (!active) return;
        window.clearTimeout(timer);
        timer = window.setTimeout(timeout, 25000);
        options?.onStart?.();
      };
      speech.onend = speech.onerror = finish;
      timer = window.setTimeout(timeout, 1800);
      synthesis.speak(speech);
    } catch {
      finish();
    }
  }

  if (synthesis.getVoices().length) begin();
  else {
    // Engines may populate the voices list after the first user interaction.
    synthesis.addEventListener("voiceschanged", begin);
    timer = window.setTimeout(begin, 180);
  }
  return () => {
    if (!active) return;
    finish();
    synthesis.cancel();
  };
}

export function startVoiceCapture(
  preferredLanguage: "hi" | "en" | "hinglish",
  onSuccess: (transcript: string, confidence: number) => void,
  onError: (reason: string) => void,
  onInterim?: (transcript: string) => void,
  onStart?: () => void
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
  let recognition: SpeechRecognitionInstance;
  try { recognition = new Ctor(); } catch {
    onError("audio_error");
    return () => {};
  }
  // A browser recognition session accepts one locale. Hinglish is best effort in hi-IN.
  recognition.lang = preferredLanguage === "en" ? "en-IN" : "hi-IN";
  recognition.interimResults = Boolean(onInterim);
  recognition.maxAlternatives = 1;
  recognition.continuous = false;

  let handled = false;
  const timeout = window.setTimeout(() => {
    if (handled) return;
    handled = true;
    onError("no_speech");
  }, 12000);
  recognition.onstart = () => { if (!handled) onStart?.(); };
  recognition.onresult = (event) => {
    if (handled) return;
    if (event.results[0]?.isFinal === false) {
      onInterim?.(event.results[0][0]?.transcript || "");
      return;
    }
    handled = true;
    window.clearTimeout(timeout);
    const alt = event.results?.[0]?.[0];
    const transcript = alt?.transcript || "";
    const confidence = typeof alt?.confidence === "number" ? alt.confidence : 0;
    if (transcript.trim()) onSuccess(transcript, confidence);
    else onError("no_speech");
  };
  recognition.onerror = (ev) => {
    if (!handled) {
      handled = true;
      window.clearTimeout(timeout);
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
    window.clearTimeout(timeout);
    handled = true;
    try {
      if (recognition.abort) recognition.abort();
      else recognition.stop();
    } catch {
      // ignore
    }
  };
}
