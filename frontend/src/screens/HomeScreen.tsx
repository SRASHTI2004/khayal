import React, { useState } from "react";
import { ArrowDown, ArrowRight, Camera, Check, Clock, CalendarClock, CircleAlert, MessageSquareHeart, Mic, MicOff, Send, Volume2, X } from "lucide-react";
import type { DoseEvent, Medicine, TabId, VoiceResponse } from "../types";
import { isSpeechRecognitionSupported } from "../utils/speech";

import { Waveform } from "../components/Waveform";
import { formatFoodLabel, formatTimeDisplay } from "../utils/i18n";

interface HomeScreenProps {
  now: string;
  name: string;
  events: DoseEvent[];
  medicines: Medicine[];
  confidence: number | null;
  capture: "idle" | "starting" | "listening";
  processing: boolean;
  speaking: boolean;
  voiceError: string;
  onNavigate: (tab: TabId) => void;
  lastHeard: string;
  lastResponse: VoiceResponse | null;
  activeDueEvent: DoseEvent | null;
  pendingSetup: Record<string, unknown> | null;
  pendingDisambiguation: Record<string, unknown> | null;
  onMicTap: () => void;
  onReadScreen: () => void;
  onSendTextCommand: (text: string, confidence?: number) => void;
  onConfirmSetupYes: () => void;
  onConfirmSetupNo: () => void;
  onOpenStripCamera: () => void;
  onDoseAction: (eventId: number, action: "taken" | "snooze" | "skip", words?: string) => void;
  onSelectCandidate: (name: string) => void;
  onConfirmMessageSon: (yes: boolean) => void;
}

export const HomeScreen: React.FC<HomeScreenProps> = ({
  now, name, events, medicines, confidence,
  capture, processing, speaking, voiceError, onNavigate,
  lastHeard,
  lastResponse,
  activeDueEvent,
  pendingSetup,
  pendingDisambiguation,
  onMicTap,
  onReadScreen,
  onSendTextCommand,
  onConfirmSetupYes,
  onConfirmSetupNo,
  onOpenStripCamera,
  onDoseAction,
  onSelectCandidate,
  onConfirmMessageSon,
}) => {
  const [typedInput, setTypedInput] = useState("");
  const current = new Date(now + "+05:30").getTime();
  const remaining = events.filter(e => ["pending", "due", "snoozed"].includes(e.status)).map(e => ({
    name: e.medicine_name, strength: e.strength, dose: e.dose, unit: e.dose_unit,
    food: e.food_instruction, time: e.status === "snoozed" && e.next_reminder_at
      ? e.next_reminder_at.slice(11, 16) : e.scheduled_time,
    at: new Date((e.status === "snoozed" && e.next_reminder_at || e.scheduled_at) + "+05:30").getTime(),
    tomorrow: false,
  }));
  const tomorrow = medicines.flatMap(m => m.times.map(time => ({
    name: m.name, strength: m.strength, dose: m.dose, unit: m.dose_unit,
    food: m.food_instruction, time,
    at: new Date(now.slice(0, 10) + "T" + time + ":00+05:30").getTime() + 86400000,
    tomorrow: true,
  })));
  const next = [...remaining, ...tomorrow].sort((a, b) => a.at - b.at)[0];
  const taken = events.filter(e => e.status === "taken").length;
  const draftReady = Boolean(pendingSetup?.name && pendingSetup.strength && pendingSetup.dose &&
    pendingSetup.food_instruction && Array.isArray(pendingSetup.times) && pendingSetup.times.length &&
    (!pendingSetup._times_required || pendingSetup.times.length === pendingSetup._times_required));
  const micSupported = isSpeechRecognitionSupported();
  const state = capture !== "idle" ? capture : processing ? "processing" : speaking ? "speaking"
    : voiceError || lastResponse?.needs_repeat ? "error"
    : (draftReady || pendingDisambiguation) ? "confirm"
    : lastResponse && ["medicine_saved", "dose_taken", "dose_snooze", "dose_skip", "refill_stock", "family_messaged"].includes(lastResponse.intent)
      ? "success" : "idle";
  const status = {
    idle: "", starting: "माइक खुल रहा है • Starting microphone",
    listening: "सुन रहे हैं • Listening", processing: "देख रहे हैं • Checking your request",
    speaking: "ख़याल बोल रहा है • Khayal is speaking",
    confirm: "पुष्टि करें • Please review and confirm",
    success: "दर्ज हो गया • Recorded",
    error: voiceError || "फिर कोशिश करें • Try again or type your request",
  }[state];
  const OrbIcon = capture !== "idle" ? MicOff : state === "success" ? Check
    : state === "error" ? CircleAlert : state === "confirm" ? MessageSquareHeart
    : state === "speaking" ? Volume2 : state === "processing" ? Clock : Mic;

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!typedInput.trim()) return;
    onSendTextCommand(typedInput.trim(), 0.92);
    setTypedInput("");
  };

  const samplePhrases = [
    ["आज कौन सी दवाएँ हैं?", "What medicines are scheduled today?"],
    ["अगली दवा कब है?", "When is my next medicine due?"],
    ["किस दवा का स्टॉक कम है?", "Which tablet is finishing soon?"],
  ];

  return (
    <div className="home-layout">
      <header className="home-greeting">
        <div><div className="eyebrow" lang="hi">आपका दवा साथी</div>
          <h1>Namaste, {name} ji<span aria-hidden="true">.</span></h1>
          <p lang="hi">नमस्ते, {name === "Kamla" ? "कमला" : name} जी</p></div>
        {now && <div className="home-date"><CalendarClock aria-hidden="true"/>
          {new Date(current).toLocaleDateString("en-IN", {timeZone: "Asia/Kolkata", weekday: "long", day: "numeric", month: "long"})}
        </div>}
      </header>
      <section className="hero" aria-labelledby="voice-heading" data-voice-state={state}>
        <div className="hero-title"><h2 id="voice-heading" lang="hi">मुझसे बात करें</h2><p>Talk to Khayal</p></div>
        <div className="mic-stage">
          <button className="mic-ring" aria-pressed={capture !== "idle"}
            aria-label={capture !== "idle" ? "रोकें • Stop listening" : "मुझसे बात करें • Talk to Khayal • Tap to speak"}
            disabled={processing} onClick={onMicTap}>
            <OrbIcon size={54} aria-hidden="true" strokeWidth={1.6}/>
          </button>
          {speaking && <Waveform />}
        </div>
        <div className="orb-caption" role="status">{status || (micSupported ? "माइक दबाएँ • Tap to speak" : "माइक उपलब्ध नहीं • Type your request below")}</div>
        <a className="btn hero-text-link" href="#text-command"><ArrowDown size={18}/> लिखें • Type instead</a>
        {(lastHeard || confidence !== null) && <div className="transcript" aria-live="polite">
          <strong>सुना गया • Words heard</strong><p>{lastHeard}</p>
          {confidence !== null && <span>Confidence {Math.round(confidence * 100)}%</span>}
        </div>}
      </section>
      <div className="voice-controls">
        {lastResponse && (
          <section className="card voice-reply">
            <div className="row between"><h2>ख़याल का जवाब • Khayal’s reply</h2>
              <button type="button" className="btn btn-soft" disabled={processing} onClick={() => onSendTextCommand("__REPLAY_SPOKEN__")}>
                <Volume2 size={18}/> दोबारा सुनें • Replay
              </button></div>
            <p lang={lastResponse.reply_lang} aria-live="polite">{lastResponse.reply_text}</p>
          </section>
        )}

        {/* Noise / Low Confidence Fallback Buttons */}
        {(lastResponse?.show_noise_buttons || voiceError) && activeDueEvent && (
          <div style={{ width: "100%", display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
            <p style={{gridColumn:"1/-1"}}>दवा • {activeDueEvent.medicine_name} {activeDueEvent.strength} · {formatTimeDisplay(activeDueEvent.scheduled_time)}</p>
            <button
              type="button"
              className="btn btn-success"
              style={{ minHeight: 68 }}
              onClick={() => onDoseAction(activeDueEvent.id, "taken", "Le li (button after noise)")}
            >
              <Check size={24} />
              <div className="bilingual-btn">
                <span className="bilingual-hi">ले ली</span>
                <span className="bilingual-en">Le li (Taken)</span>
              </div>
            </button>
            <button
              type="button"
              className="btn btn-amber"
              style={{ minHeight: 68 }}
              onClick={() => onDoseAction(activeDueEvent.id, "snooze", "Baad mein (button after noise)")}
            >
              <Clock size={24} />
              <div className="bilingual-btn">
                <span className="bilingual-hi">बाद में</span>
                <span className="bilingual-en">Baad mein (Later)</span>
              </div>
            </button>
          </div>
        )}

        {/* Pending Setup Confirmation Card (Step 1) */}
        {pendingSetup && !draftReady && <button type="button" className="btn btn-outline" disabled={processing} onClick={onConfirmSetupNo}>रद्द करें • Cancel setup</button>}
        {pendingSetup && draftReady && (
          <section className="card confirm-card">
            <h2>नई दवाई की पुष्टि • Confirm New Medicine</h2>
            <p>Check the medicine strip and schedule before saving. You can say a correction or cancel. Voice setup starts with an estimated 15 tablets. Edit stock in Schedule.</p>
            <div style={{ fontSize: "1.05rem", fontWeight: 700 }}>
              {String(pendingSetup.name)} {String(pendingSetup.strength || "")} •{" "}
              {String(pendingSetup.dose ?? "—")} tablet •{" "}
              {Array.isArray(pendingSetup.times) ? pendingSetup.times.map(t => formatTimeDisplay(String(t))).join(", ") : "—"} •{" "}
              {formatFoodLabel(String(pendingSetup.food_instruction || ""))}
            </div>
            <button type="button" className="btn btn-outline" onClick={onOpenStripCamera}>
              <Camera size={22} />
              <div className="bilingual-btn">
                <span className="bilingual-hi">दवाई के पत्ते की फोटो जोड़ें</span>
                <span className="bilingual-en">Attach Strip Photo</span>
              </div>
            </button>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
              <button type="button" className="btn btn-success" disabled={processing} onClick={onConfirmSetupYes}>
                <Check size={22} />
                <div className="bilingual-btn">
                  <span className="bilingual-hi">हाँ, सेव करें</span>
                  <span className="bilingual-en">Yes, Save</span>
                </div>
              </button>
              <button type="button" className="btn btn-danger" disabled={processing} onClick={onConfirmSetupNo}>
                <X size={22} />
                <div className="bilingual-btn">
                  <span className="bilingual-hi">नहीं, रद्द करें</span>
                  <span className="bilingual-en">No, Cancel</span>
                </div>
              </button>
            </div>
          </section>
        )}

        {/* Ambiguity Choice Buttons (e.g. Telma vs Telsar) */}
        {pendingDisambiguation?.type === "medicine_choice" &&
          Array.isArray(pendingDisambiguation.candidates) && (
            <div style={{ width: "100%", display: "grid", gap: 10 }}>
              <div style={{ fontWeight: 800 }}>किस दवाई की बात कर रहे हैं? • Which medicine?</div>
              <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
                {(pendingDisambiguation.candidates as string[]).map((cand) => (
                  <button
                    key={cand}
                    type="button"
                    className="btn btn-primary"
                    style={{ flex: 1, minWidth: 130 }}
                    onClick={() => onSelectCandidate(cand)}
                  >
                    <span>चुनें • Select {cand}</span>
                  </button>
                ))}
                <button className="btn btn-outline" type="button" onClick={onConfirmSetupNo}>रद्द करें • Cancel</button>
              </div>
            </div>
          )}

        {/* Medical Advice Guardrail: Offer to message son */}
        {pendingDisambiguation?.type === "offer_message_son" && (
          <div style={{ width: "100%", display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => onConfirmMessageSon(true)}
            >
              <MessageSquareHeart size={20} />
              <div className="bilingual-btn">
                <span className="bilingual-hi">परिवार के लिए ड्राफ़्ट बनाएँ</span>
                <span className="bilingual-en">Prepare family draft</span>
              </div>
            </button>
            <button
              type="button"
              className="btn btn-outline"
              onClick={() => onConfirmMessageSon(false)}
            >
              <X size={20} />
              <div className="bilingual-btn">
                <span className="bilingual-hi">नहीं</span>
                <span className="bilingual-en">No, Cancel</span>
              </div>
            </button>
          </div>
        )}
      </div>

      <aside className="home-side">
        <section className="card next-card">
          <div className="card-body"><div className="eyebrow" lang="hi">अगली दवा</div><h2>Next medicine</h2>
          {next ? <><p className="next-name">{next.name} {next.strength}</p>
            <p>{next.dose} {next.unit} · {formatFoodLabel(next.food)}</p>
            <strong className="next-time"><Clock size={20}/> {next.tomorrow ? "कल • Tomorrow · " : next.at <= current ? "अभी • Due now · " : ""}{formatTimeDisplay(next.time)}</strong></>
            : <p>कोई दवा तय नहीं है • No medicine scheduled.</p>}
          </div>
          <svg className="medicine-art" viewBox="0 0 180 134" aria-hidden="true">
            <path d="M18 103C-2 62 40 14 91 15c49 1 77 33 70 66-8 42-116 66-143 22Z" fill="#cfdfc9"/>
            <path d="M119 41c8-16 21-24 36-22-3 16-16 25-36 22Zm0 0c9 0 22 7 25 16-13 4-23-3-25-16Z" fill="#729279"/>
            <g transform="rotate(-30 83 70)">
              <rect x="33" y="55" width="110" height="42" rx="21" fill="#2c5848" opacity=".15"/>
              <rect x="30" y="48" width="110" height="42" rx="21" fill="#fff8e5" stroke="#386051" strokeWidth="2"/>
              <path d="M85 48H51a21 21 0 0 0 0 42h34Z" fill="#b96850" stroke="#386051" strokeWidth="2"/>
              <path d="M50 57h20" stroke="#f5cbad" strokeWidth="3" strokeLinecap="round"/>
            </g>
            <circle cx="127" cy="100" r="16" fill="#f6e6c8" stroke="#426853" strokeWidth="2"/><path d="m119 108 16-16" stroke="#a58864" strokeWidth="2"/>
            <path d="M27 42v14m-7-7h14M155 61v12m-6-6h12" stroke="#517666" strokeWidth="2" strokeLinecap="round"/>
          </svg>
        </section>
        <section className="card today-preview">
          <div className="eyebrow" lang="hi">आज की प्रगति</div><h2>Today’s progress</h2>
          <p><strong>{taken} of {events.length}</strong> doses taken</p>
          <div className="daily-track" role="progressbar" aria-label="Doses taken today" aria-valuenow={taken} aria-valuemax={Math.max(events.length, 1)}><i style={{width: events.length ? 100 * taken / events.length + "%" : "0%"}}/></div>
          <div className="row"><button className="btn btn-soft" onClick={() => onNavigate("today")}>आज • View today <ArrowRight size={18}/></button>
          <button className="btn btn-outline" onClick={onReadScreen}><Volume2 size={18}/> सुनें • Read aloud</button></div>
        </section>
      </aside>
      <section className="card command-card" id="text-command">
        <h2>लिखें • Text command</h2>
        <form className="command-form" onSubmit={handleSubmit}>
          <input value={typedInput} onChange={e => setTypedInput(e.target.value)}
            aria-label="लिखें • Text command" placeholder="अपना सवाल लिखें • Type your request" />
          <button type="submit" className="btn btn-primary" disabled={processing || !typedInput.trim()}><Send size={20}/> भेजें • Send</button>
        </form>
        <div className="examples" aria-label="Example commands">
          {samplePhrases.map(([hi, en]) => <button type="button" className="btn btn-outline" key={en}
            disabled={processing} onClick={() => onSendTextCommand(en, 0.92)}>
            <span><span lang="hi">{hi}</span><span>{en}</span></span><ArrowRight size={18}/>
          </button>)}
        </div>
      </section>
    </div>
  );
};
