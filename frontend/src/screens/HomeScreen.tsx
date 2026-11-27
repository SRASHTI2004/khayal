import React, { useState } from "react";
import { Camera, Check, Clock, MessageSquareHeart, Mic, MicOff, Send, Volume2, X } from "lucide-react";
import type { DoseEvent, VoiceResponse } from "../types";
import { isSpeechRecognitionSupported } from "../utils/speech";

interface HomeScreenProps {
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
    <div style={{ display: "grid", gap: 18 }}>
      {/* Top Speaker Read-Aloud Banner */}
      <div className="card" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, flexWrap: "wrap", background: "#e6f4f1", borderColor: "#0f5c54" }}>
        <div>
          <h1 style={{ margin: 0, fontSize: "1.45rem", color: "#0f5c54" }}>
            नमस्ते • Namaste
          </h1>
          <div style={{ fontSize: "1rem", fontWeight: 600 }}>
            {activeDueEvent
              ? `अभी ${activeDueEvent.medicine_name} (${activeDueEvent.scheduled_time}) का समय है • Dose Due Now`
              : "माइक दबाएँ और अपनी दवाई के बारे में बोलें • Tap mic and speak"}
          </div>
        </div>
        <button
          type="button"
          className="btn btn-primary"
          onClick={onReadScreen}
          aria-label="Read screen aloud"
        >
          <Volume2 size={24} />
          <div className="bilingual-btn">
            <span className="bilingual-hi">स्क्रीन सुनें</span>
            <span className="bilingual-en">Read Aloud</span>
          </div>
        </button>
      </div>

      {/* Central Very Large Microphone Button */}
      <div className="card" style={{ display: "flex", flexDirection: "column", alignItems: "center", padding: "28px 18px", gap: 16 }}>
        <button
          type="button"
          className={`mic-ring ${listening ? "listening" : ""}`}
          onClick={onMicTap}
          aria-label="Tap microphone to speak"
        >
          {listening ? <MicOff size={56} /> : <Mic size={56} />}
          <span style={{ fontSize: "1.2rem", fontWeight: 800 }}>
            {listening ? "सुन रही हूँ..." : "बोलें"}
          </span>
          <span style={{ fontSize: "0.92rem", fontWeight: 700 }}>
            {listening ? "Listening..." : "Tap to Speak"}
          </span>
        </button>

        {!micSupported && (
          <div style={{ fontSize: "0.9rem", color: "#b45309", fontWeight: 700, textAlign: "center" }}>
            Browser Web Speech mic is unavailable here — use the voice text box below to test every voice command.
          </div>
        )}

        {lastHeard && (
          <div
            style={{
              width: "100%",
              background: "#f3f4f6",
              borderRadius: 12,
              padding: "10px 14px",
              border: "1.5px solid #9ca3af",
            }}
          >
            <div style={{ fontSize: "0.82rem", fontWeight: 700, color: "#4b5563" }}>
              सुना गया • Words Heard:
            </div>
            <div style={{ fontSize: "1.1rem", fontWeight: 700 }}>"{lastHeard}"</div>
          </div>
        )}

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
                    <span>{cand}</span>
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
      <div className="card">
        <div style={{ fontWeight: 800, marginBottom: 8 }}>
          आवाज़ लिखें या टेस्ट करें • Voice Text & Noise Simulator
        </div>
        <form onSubmit={handleSubmit} style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <input
            type="text"
            value={typedInput}
            onChange={(e) => setTypedInput(e.target.value)}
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
          <button
            type="button"
            className="btn btn-soft"
            onClick={() => onSendTextCommand("shor tv cooker aawaz unclear", 0.3)}
          >
            <span>शोर टेस्ट • Test Noise</span>
          </button>
        </form>

        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 12 }}>
          {samplePhrases.map((phrase) => (
            <button
              key={phrase}
              type="button"
              className="btn btn-soft"
              style={{ minHeight: 38, padding: "6px 12px", fontSize: "0.85rem" }}
              onClick={() => onSendTextCommand(phrase, 0.92)}
            >
              "{phrase}"
            </button>
          ))}
        </div>
      </div>
    </div>
  );
};
