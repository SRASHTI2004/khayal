import React, { useState } from "react";
import { Camera, Check, Clock, Activity, Sunrise, CalendarClock, Pill, MessageSquareHeart, Mic, MicOff, Send, Volume2, X } from "lucide-react";
import type { DoseEvent, Medicine, VoiceResponse } from "../types";
import { isSpeechRecognitionSupported } from "../utils/speech";

import { Waveform } from "../components/Waveform";
import { formatFoodLabel, formatTimeDisplay } from "../utils/i18n";

interface HomeScreenProps {
  now: string;
  name: string;
  age: number;
  events: DoseEvent[];
  medicines: Medicine[];
  confidence: number | null;
  listening: boolean;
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
  now, name, age, events, medicines, confidence,
  listening,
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
  const remaining = events.filter(e => ["pending","due","snoozed"].includes(e.status)).map(e => ({
    name: e.medicine_name, strength: e.strength, food: e.food_instruction, time: e.scheduled_time,
    at: new Date((e.status === "snoozed" && e.next_reminder_at || e.scheduled_at) + "+05:30").getTime(),
  }));
  const tomorrow = medicines.flatMap(m => m.times.map(time => ({
    name: m.name, strength: m.strength, food: m.food_instruction, time,
    at: new Date(now.slice(0,10) + "T" + time + ":00+05:30").getTime() + 86400000,
  })));
  const next = [...remaining, ...tomorrow].sort((a,b) => a.at-b.at)[0];
  const minutes = next ? Math.max(0, Math.ceil((next.at-current)/60000)) : 0;
  const micSupported = isSpeechRecognitionSupported();

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!typedInput.trim()) return;
    onSendTextCommand(typedInput.trim(), 0.92);
    setTypedInput("");
  };

  const samplePhrases = [
    "Telma 40, one tablet at 8:00, after breakfast, daily",
    "BP wali tablet le li",
    "What medicines are due today?",
    "Which tablet is finishing soon?",
    "Was last night's tablet taken?",
    "Is patte mein 4 goli bachi hain",
    "Hindi mein boliye",
    "Should I stop this tablet?",
  ];

  return (
    <div className="home-layout">
      <section className="hero">
        <div className="hero-title">
          <div className="hero-meta"><Sunrise aria-hidden="true" /> {name} · {age} वर्ष</div>
          <h1>सुप्रभात, {name === "Kamla" ? "कमला" : name} जी</h1>
          <p>Suprabhat, {name} ji</p>
        </div>
        <div className="mic-stage">
          <button className={`mic-ring ${listening ? "listening" : ""}`} aria-pressed={listening}
            aria-label={listening ? "रोकें • Stop listening" : "बोलें • Tap to speak"} onClick={onMicTap}>
            {listening ? <MicOff size={46} /> : <Mic size={46} />}
            <strong>{listening ? "रोकें" : "बोलें"}</strong><span>{listening ? "Stop listening" : "Tap to speak"}</span>
          </button>
          {listening && <Waveform />}
        </div>
        <div className="transcript" aria-live="polite">
          <Activity /><div><strong>{listening ? "सुन रहे हैं • Listening" : "सुना गया • Words heard"}</strong>
          <p>{lastHeard || (listening ? "बोलिए… • Speak now…" : "माइक दबाकर बोलें • Tap the mic to begin.")}</p>
          {confidence !== null && <span>विश्वास • Confidence {Math.round(confidence * 100)}%</span>}</div>
        </div>
        {!micSupported && <p>माइक उपलब्ध नहीं है • Use the text command below.</p>}
      </section>
      <aside className="home-side">
        <section className="card next-card">
          <div className="next-art" aria-hidden="true"><Sunrise size={52}/><i/><b/></div>
          <div className="card-body"><div className="eyebrow"><CalendarClock /> अगली दवा</div>
          <h2>Next medicine</h2>
          {next ? <><p className="next-name"><Pill /> {next.name} {next.strength}</p>
            <p>{formatTimeDisplay(next.time)} · {formatFoodLabel(next.food)}</p>
            <strong className="badge badge-due"><Clock />{minutes ? `${minutes} मिनट • In ${minutes} min` : "अभी • Due now"}</strong></>
            : <p>कोई दवा तय नहीं है • No medicine scheduled.</p>}
          </div>
        </section>
        <button className="btn btn-outline read-home" onClick={onReadScreen}><Volume2/> स्क्रीन सुनें • Read Aloud</button>
      </aside>
      <div className="voice-controls">
        {lastResponse && (
          <div
            style={{
              width: "100%",
              background: "#fffdf7",
              borderRadius: 14,
              padding: "14px 16px",
              border: "2.5px solid #0f5c54",
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 4 }}>
              <span style={{ fontSize: "0.85rem", fontWeight: 800, color: "#0f5c54" }}>
                ख़याल का जवाब • Khayal Reply
              </span>
              <button
                type="button"
                className="btn btn-soft"
                style={{ minHeight: 36, padding: "4px 10px", fontSize: "0.85rem" }}
                onClick={() => onSendTextCommand("__REPLAY_SPOKEN__")}
              >
                <Volume2 size={16} />
                <span>दोबारा सुनें • Replay</span>
              </button>
            </div>
            <div style={{ fontSize: "1.22rem", fontWeight: 700, color: "#111827" }}>
              {lastResponse.reply_text}
            </div>
          </div>
        )}

        {/* Noise / Low Confidence Fallback Buttons */}
        {lastResponse?.show_noise_buttons && (
          <div style={{ width: "100%", display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
            <button
              type="button"
              className="btn btn-success"
              style={{ minHeight: 68 }}
              onClick={() =>
                activeDueEvent
                  ? onDoseAction(activeDueEvent.id, "taken", "Le li (button after noise)")
                  : onSendTextCommand("le li", 0.95)
              }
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
              onClick={() =>
                activeDueEvent
                  ? onDoseAction(activeDueEvent.id, "snooze", "Baad mein (button after noise)")
                  : onSendTextCommand("baad mein", 0.95)
              }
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
        {pendingSetup && (
          <div
            style={{
              width: "100%",
              background: "#fef3c7",
              border: "2.5px solid #d97706",
              borderRadius: 16,
              padding: 16,
              display: "grid",
              gap: 12,
            }}
          >
            <div style={{ fontWeight: 800, fontSize: "1.15rem" }}>
              नई दवाई की पुष्टि • Confirm New Medicine
            </div>
            <div style={{ fontSize: "1.05rem", fontWeight: 700 }}>
              {String(pendingSetup.name)} {String(pendingSetup.strength || "")} •{" "}
              {String(pendingSetup.dose || 1)} tablet •{" "}
              {Array.isArray(pendingSetup.times) ? pendingSetup.times.join(", ") : "08:00"} •{" "}
              {String(pendingSetup.food_instruction || "")}
            </div>
            <button type="button" className="btn btn-outline" onClick={onOpenStripCamera}>
              <Camera size={22} />
              <div className="bilingual-btn">
                <span className="bilingual-hi">पत्ता कैमरा को दिखाएँ</span>
                <span className="bilingual-en">Show Strip Photo (Confirm Spelling)</span>
              </div>
            </button>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
              <button type="button" className="btn btn-success" onClick={onConfirmSetupYes}>
                <Check size={22} />
                <div className="bilingual-btn">
                  <span className="bilingual-hi">हाँ, सेव करें</span>
                  <span className="bilingual-en">Yes, Save</span>
                </div>
              </button>
              <button type="button" className="btn btn-danger" onClick={onConfirmSetupNo}>
                <X size={22} />
                <div className="bilingual-btn">
                  <span className="bilingual-hi">नहीं, रद्द करें</span>
                  <span className="bilingual-en">No, Cancel</span>
                </div>
              </button>
            </div>
          </div>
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
                <span className="bilingual-hi">बेटे को संदेश भेजें</span>
                <span className="bilingual-en">Message Son</span>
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

      {/* Text & Noise Simulation Backup Bar */}
      <div className="card command-card">
        <h2>
          लिखकर बोलें • Text command
        </h2>
        <form onSubmit={handleSubmit} style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <input
            type="text"
            value={typedInput}
            onChange={(e) => setTypedInput(e.target.value)}
            aria-label="आवाज़ लिखें • Text command"
            placeholder="उदा. Telma forty, subah nashte ke baad, roz"
            style={{
              flex: 1,
              minWidth: 200,
              minHeight: 52,
              padding: "10px 14px",
              borderRadius: 12,
              border: "2px solid #374151",
              fontSize: "1rem",
            }}
          />
          <button type="submit" className="btn btn-primary">
            <Send size={20} />
            <span>भेजें • Send</span>
          </button>

        </form>

        <details className="samples"><summary>उदाहरण • Sample commands</summary><div className="row">
          {samplePhrases.map((phrase) => (
            <button
              key={phrase}
              type="button"
              className="btn btn-soft"
              style={{ minHeight: 38, padding: "6px 12px", fontSize: "0.85rem" }}
              onClick={() => onSendTextCommand(phrase, 0.92)}
            >
              आज़माएँ • Try “{phrase}”
            </button>
          ))}
        </div></details>
      </div>
    </div>
  );
};
