import React from "react";
import { BellRing, CheckCircle2, Clock, Mic, Volume2, XCircle } from "lucide-react";
import type { DoseEvent } from "../types";
import { formatFoodLabel, formatTimeDisplay } from "../utils/i18n";

import { useDialogFocus } from "./useDialogFocus";

interface ReminderModalProps {
  event: DoseEvent;
  louder: boolean;
  onTaken: () => void;
  onSnooze: () => void;
  onSkip: () => void;
  onSpeakReminder: () => void;
  onVoiceReply: () => void;
  onDismiss: () => void;
}

export const ReminderModal: React.FC<ReminderModalProps> = ({
  event,
  louder,
  onTaken,
  onSnooze,
  onSkip,
  onSpeakReminder,
  onVoiceReply,
  onDismiss,
}) => {
  const dialog = useDialogFocus(onDismiss);
  return (
    <div
      ref={dialog}
      role="dialog"
      aria-modal="true"
      aria-label="Medicine Reminder"
      style={{
        position: "fixed",
        inset: 0,
        background: "rgba(17, 24, 39, 0.78)",
        zIndex: 60,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: 16,
      }}
    >
      <div
        className="card"
        style={{
          width: "100%",
          maxWidth: 480,
          border: "4px solid #d97706",
          background: "#fffdf7",
        }}
      >
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
          <span className="badge badge-due" style={{ fontSize: "0.95rem" }}>
            <BellRing size={18} />
            <span>
              {louder
                ? "तेज़ आवाज़ रिमाइंडर • Louder Repeat"
                : `दवाई का समय • Reminder (${event.reminder_attempt}/3)`}
            </span>
          </span>
          <button
            type="button"
            className="btn btn-soft"
            style={{ minHeight: 42, padding: "4px 10px" }}
            onClick={onSpeakReminder}
            aria-label="Read reminder aloud"
          >
            <Volume2 size={20} />
            <span>सुनें • Speak</span>
          </button>
        </div>

        <h2 style={{ fontSize: "1.8rem", margin: "14px 0 6px", color: "#0f5c54" }}>
          {event.medicine_name} {event.strength}
        </h2>
        <div style={{ fontSize: "1.15rem", fontWeight: 700, marginBottom: 6 }}>
          {event.dose} {event.dose_unit} • {formatTimeDisplay(event.scheduled_time)}
        </div>
        <div style={{ fontSize: "1.05rem", color: "#374151", fontWeight: 600, marginBottom: 12 }}>
          {formatFoodLabel(event.food_instruction)}
        </div>

        {event.photo && (
          <img
            src={event.photo}
            alt={`${event.medicine_name} strip`}
            style={{
              width: "100%",
              maxHeight: 160,
              objectFit: "cover",
              borderRadius: 12,
              border: "2px solid #d1d5db",
              marginBottom: 14,
            }}
          />
        )}

        <div style={{ display: "grid", gap: 10 }}>
          <button type="button" className="btn btn-success" style={{ minHeight: 64 }} onClick={onTaken}>
            <CheckCircle2 size={26} />
            <div className="bilingual-btn">
              <span className="bilingual-hi">ले ली</span>
              <span className="bilingual-en">Taken (Le li)</span>
            </div>
          </button>

          <button type="button" className="btn btn-amber" style={{ minHeight: 60 }} onClick={onSnooze}>
            <Clock size={24} />
            <div className="bilingual-btn">
              <span className="bilingual-hi">बाद में (15 मिनट)</span>
              <span className="bilingual-en">Remind Later (Baad mein)</span>
            </div>
          </button>

          <button type="button" className="btn btn-outline" style={{ minHeight: 56 }} onClick={onSkip}>
            <XCircle size={22} />
            <div className="bilingual-btn">
              <span className="bilingual-hi">नहीं लेनी</span>
              <span className="bilingual-en">Skip Dose (Nahi leni)</span>
            </div>
          </button>

          <div style={{ display: "flex", gap: 10 }}>
            <button type="button" className="btn btn-primary" style={{ flex: 1 }} onClick={onVoiceReply}>
              <Mic size={20} />
              <span>बोलकर जवाब दें • Voice Reply</span>
            </button>
            <button type="button" className="btn btn-soft" onClick={onDismiss}>
              <span>बंद • Close</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
