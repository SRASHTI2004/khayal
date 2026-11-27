import React from "react";
import { CheckCircle2, Clock, Volume2, XCircle } from "lucide-react";
import type { DoseEvent } from "../types";
import { formatFoodLabel, formatStatusLabel, formatTimeDisplay } from "../utils/i18n";

interface TodayScreenProps {
  events: DoseEvent[];
  onDoseAction: (eventId: number, action: "taken" | "snooze" | "skip") => void;
  onReadAloud: () => void;
}

export const TodayScreen: React.FC<TodayScreenProps> = ({
  events,
  onDoseAction,
  onReadAloud,
}) => {
  return (
    <div style={{ display: "grid", gap: 14 }}>
      <div className="card" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
        <div>
          <h2 style={{ margin: 0, fontSize: "1.5rem" }}>आज की दवाइयाँ • Today's Medicines</h2>
          <div style={{ color: "#374151", fontWeight: 600 }}>
            {events.length} कुल खुराक • {events.filter((e) => e.status === "taken").length} ली गईं
          </div>
        </div>
        <button type="button" className="btn btn-primary" onClick={onReadAloud}>
          <Volume2 size={22} />
          <div className="bilingual-btn">
            <span className="bilingual-hi">आज की सूची सुनें</span>
            <span className="bilingual-en">Read Today Aloud</span>
          </div>
        </button>
      </div>

      {events.length === 0 ? (
        <div className="card" style={{ textAlign: "center", padding: 30 }}>
          <p style={{ fontSize: "1.2rem", fontWeight: 700, margin: 0 }}>
            आज के लिए कोई दवाई सेव नहीं है। ऊपर "Try with Demo Data" दबाएँ या बोलकर दवाई जोड़ें।
          </p>
        </div>
      ) : (
        <div className="desktop-grid-2" style={{ display: "grid", gap: 14 }}>
          {events.map((ev) => {
            const st = formatStatusLabel(ev.status);
            const actionable = ev.status === "due" || ev.status === "snoozed" || ev.status === "pending";
            return (
              <div
                key={ev.id}
                className="card"
                style={{
                  borderColor: ev.status === "due" ? "#d97706" : ev.status === "missed" ? "#b91c1c" : "#d1d5db",
                  borderWidth: ev.status === "due" ? 3 : 2,
                  display: "grid",
                  gap: 10,
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 8 }}>
                  <div>
                    <div style={{ fontSize: "1.15rem", fontWeight: 800, color: "#0f5c54" }}>
                      {formatTimeDisplay(ev.scheduled_time)}
                    </div>
                    <h3 style={{ margin: "2px 0", fontSize: "1.45rem" }}>
                      {ev.medicine_name} {ev.strength}
                    </h3>
                  </div>
                  <span className={`badge ${st.cls}`}>
                    {st.hi} • {st.en}
                  </span>
                </div>

                <div style={{ fontWeight: 700, color: "#1f2937" }}>
                  {ev.dose} {ev.dose_unit} • {formatFoodLabel(ev.food_instruction)}
                </div>

                {ev.photo && (
                  <img
                    src={ev.photo}
                    alt={`${ev.medicine_name} strip`}
                    style={{ width: "100%", maxHeight: 120, objectFit: "cover", borderRadius: 10 }}
                  />
                )}

                {ev.words_heard && (
                  <div style={{ fontSize: "0.9rem", color: "#374151", background: "#f3f4f6", padding: "6px 10px", borderRadius: 8 }}>
                    सुना गया • Heard: "{ev.words_heard}"
                  </div>
                )}

                {actionable && (
                  <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 8 }}>
                    <button
                      type="button"
                      className="btn btn-success"
                      style={{ padding: "8px 6px" }}
                      onClick={() => onDoseAction(ev.id, "taken")}
                    >
                      <CheckCircle2 size={18} />
                      <div className="bilingual-btn">
                        <span className="bilingual-hi">ले ली</span>
                        <span className="bilingual-en">Taken</span>
                      </div>
                    </button>
                    <button
                      type="button"
                      className="btn btn-amber"
                      style={{ padding: "8px 6px" }}
                      onClick={() => onDoseAction(ev.id, "snooze")}
                    >
                      <Clock size={18} />
                      <div className="bilingual-btn">
                        <span className="bilingual-hi">बाद में</span>
                        <span className="bilingual-en">Later</span>
                      </div>
                    </button>
                    <button
                      type="button"
                      className="btn btn-outline"
                      style={{ padding: "8px 6px" }}
                      onClick={() => onDoseAction(ev.id, "skip")}
                    >
                      <XCircle size={18} />
                      <div className="bilingual-btn">
                        <span className="bilingual-hi">छोड़ें</span>
                        <span className="bilingual-en">Skip</span>
                      </div>
                    </button>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
