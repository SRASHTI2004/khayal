import React from "react";
import { AlertTriangle, CalendarCheck, Send, Volume2 } from "lucide-react";
import type { WeeklySummary } from "../types";

interface WeeklySummaryScreenProps {
  summary: WeeklySummary | null;
  onSendSundayAlert: () => Promise<void>;
  onReadAloud: () => void;
}

export const WeeklySummaryScreen: React.FC<WeeklySummaryScreenProps> = ({
  summary,
  onSendSundayAlert,
  onReadAloud,
}) => {
  if (!summary) {
    return <div className="card">लोड हो रहा है • Loading weekly summary...</div>;
  }

  return (
    <div style={{ display: "grid", gap: 16 }}>
      <div className="card" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
        <div>
          <h2 style={{ margin: 0, fontSize: "1.5rem" }}>साप्ताहिक सारांश • Weekly Summary</h2>
          <div style={{ color: "#374151", fontWeight: 600 }}>
            {summary.start_date} → {summary.end_date} (रविवार परिवार रिपोर्ट • Sunday Family Report)
          </div>
        </div>
        <button type="button" className="btn btn-primary" onClick={onReadAloud}>
          <Volume2 size={20} />
          <span>सुनें • Read Aloud</span>
        </button>
      </div>

      <div className="desktop-grid-2" style={{ display: "grid", gap: 12 }}>
        <div className="card" style={{ background: "#dcfce7", borderColor: "#15803d" }}>
          <div style={{ fontSize: "0.95rem", fontWeight: 700, color: "#14532d" }}>
            समय पर ली गई • Taken on Time
          </div>
          <div style={{ fontSize: "2.4rem", fontWeight: 800, color: "#14532d" }}>
            {summary.taken_on_time} / {summary.total_scheduled}
          </div>
          <div style={{ fontWeight: 700 }}>{summary.adherence_percent}% नियमितता • Adherence</div>
        </div>

        <div className="card" style={{ background: "#fee2e2", borderColor: "#b91c1c" }}>
          <div style={{ fontSize: "0.95rem", fontWeight: 700, color: "#7f1d1d" }}>
            छूटी और स्किप • Missed & Skipped
          </div>
          <div style={{ fontSize: "2.4rem", fontWeight: 800, color: "#7f1d1d" }}>
            {summary.missed_count} Missed • {summary.skipped_count} Skipped
          </div>
          <div style={{ fontWeight: 700 }}>{summary.pending_count} अभी बाकी • Pending</div>
        </div>
      </div>

      <div className="card" style={{ display: "grid", gap: 10 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <AlertTriangle size={22} color="#b45309" />
          <h3 style={{ margin: 0 }}>रीफिल ज़रूरी (&lt; 5 दिन) • Medicines to Refill</h3>
        </div>
        {summary.refill_medicines.length === 0 ? (
          <div style={{ fontWeight: 600, color: "#15803d" }}>
            सभी दवाइयों का 5 दिन से अधिक स्टॉक उपलब्ध है • All medicines stocked for 5+ days.
          </div>
        ) : (
          <div style={{ display: "grid", gap: 8 }}>
            {summary.refill_medicines.map((m) => (
              <div
                key={m.id}
                style={{
                  padding: "10px 14px",
                  borderRadius: 12,
                  background: "#fef3c7",
                  border: "1.5px solid #d97706",
                  fontWeight: 700,
                }}
              >
                {m.name} {m.strength} — केवल {m.stock_count} गोलियाँ बची (~{m.days_left} दिन)
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="card" style={{ display: "grid", gap: 12 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <CalendarCheck size={22} color="#0f5c54" />
          <h3 style={{ margin: 0 }}>रविवार परिवार संदेश • Sunday Family Message</h3>
        </div>
        <div style={{ fontWeight: 700, color: "#0f5c54" }}>{summary.summary_text_hi}</div>
        <div style={{ color: "#374151" }}>{summary.summary_text_en}</div>
        <button type="button" className="btn btn-success" onClick={onSendSundayAlert}>
          <Send size={20} />
          <div className="bilingual-btn">
            <span className="bilingual-hi">परिवार आउटबॉक्स में भेजें</span>
            <span className="bilingual-en">Send Sunday Summary to Family Outbox</span>
          </div>
        </button>
      </div>
    </div>
  );
};
