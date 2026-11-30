import React, { useEffect, useState } from "react";
import { Activity, Bell, CheckCircle2, HeartHandshake, TriangleAlert, ExternalLink, MessageCircle, Save, ShieldCheck, Volume2 } from "lucide-react";
import type { AuditLogItem, FamilyContact, FamilyOutboxItem } from "../types";

interface FamilyScreenProps {
  contact: FamilyContact | null;
  outbox: FamilyOutboxItem[];
  auditLogs: AuditLogItem[];
  onSaveContact: (data: Omit<FamilyContact, "id">) => Promise<void>;
  onReadAloud: () => void;
}

export const FamilyScreen: React.FC<FamilyScreenProps> = ({
  contact,
  outbox,
  auditLogs,
  onSaveContact,
  onReadAloud,
}) => {
  const [name, setName] = useState(contact?.name || "");
  const [relation, setRelation] = useState(contact?.relation || "");
  const [phone, setPhone] = useState(contact?.phone || "");
  const [saveError,setSaveError] = useState(false);
  const [savedToast, setSavedToast] = useState(false);

  useEffect(() => {
    if (contact) {
      setName(contact.name);
      setRelation(contact.relation);
      setPhone(contact.phone);
    }
  }, [contact]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaveError(false);
    await onSaveContact({ name, relation, phone, is_primary: true });
    setSavedToast(true);
    setTimeout(() => setSavedToast(false), 2000);
  };

  return (
    <div style={{ display: "grid", gap: 16 }}>
      <header className="page-head">
        <div>
          <div className="eyebrow">अपना परिवार</div><h1>Family circle</h1>
          <div style={{ color: "#374151", fontWeight: 600 }}>
            दवा का हाल परिवार के साथ बाँटें • Share medicine updates with someone you trust.
          </div>
        </div>
        <button type="button" className="btn btn-primary" onClick={onReadAloud}>
          <Volume2 size={20} />
          <span>सुनें • Read Outbox</span>
        </button>
      </header>

      <div className="family-grid">
      <form onSubmit={evt => handleSave(evt).catch(() => setSaveError(true))} className="card contact-card">
        <div className="contact-icon"><HeartHandshake size={32}/></div><h2>परिवार का संपर्क • Care contact</h2>
        {saveError && <p role="alert">संपर्क सेव नहीं हुआ • Could not save contact.</p>}
        <p>{contact ? contact.name + " · " + contact.relation : "अपना संपर्क जोड़ें • Add a contact"}</p>
        <div className="desktop-grid-2 form-fields" style={{ display: "grid", gap: 10 }}>
          <label>नाम • Name<input required
            value={name}
            onChange={(e) => setName(e.target.value)}
            aria-label="नाम • Contact Name"
            placeholder="नाम • Contact Name"
            style={{ minHeight: 48, padding: 10, borderRadius: 10, border: "2px solid #9ca3af", fontSize: "1rem" }}
          />
          </label><label>रिश्ता • Relation<input required
            value={relation}
            onChange={(e) => setRelation(e.target.value)}
            aria-label="रिश्ता • Relation (Son / Daughter)"
            placeholder="रिश्ता • Relation (Son / Daughter)"
            style={{ minHeight: 48, padding: 10, borderRadius: 10, border: "2px solid #9ca3af", fontSize: "1rem" }}
          />
          </label><label>फ़ोन • WhatsApp number<input required type="tel"
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            aria-label="फ़ोन • WhatsApp Number (+91...)"
            placeholder="फ़ोन • WhatsApp Number (+91...)"
            style={{ minHeight: 48, padding: 10, borderRadius: 10, border: "2px solid #9ca3af", fontSize: "1rem" }}
          />
          </label><button type="submit" className="btn btn-primary">
            <Save size={20} />
            <span>{savedToast ? "सेव हो गया! • Saved!" : "संपर्क सेव करें • Save Contact"}</span>
          </button>
        </div>
      </form>

      {/* Family Outbox (Simulated WhatsApp Alerts) */}
      <div className="card" style={{ display: "grid", gap: 12 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <MessageCircle size={24} color="#15803d" />
          <h2>परिवार के ड्राफ़्ट • Family outbox ({outbox.length})</h2>
        </div>
        <div style={{ fontSize: "0.9rem", color: "#374151" }}>
          ये संदेश ड्राफ़्ट हैं। • Open a draft in WhatsApp to review and send it yourself.
        </div>
        {outbox.length === 0 ? (
          <div style={{ padding: 14, background: "#f3f4f6", borderRadius: 12, fontWeight: 600 }}>
            अभी कोई अलर्ट नहीं है • No alerts in outbox yet.
          </div>
        ) : (
          <div style={{ display: "grid", gap: 10 }}>
            {outbox.map((item) => (
              <div
                key={item.id} className="message-bubble"
              >
                <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 6 }}>
                  <span className={`badge ${["missed_dose","refill"].includes(item.alert_type) ? "badge-missed" : "badge-taken"}`}>
                    {["missed_dose","refill"].includes(item.alert_type) ? <TriangleAlert/> : <Bell/>}
                    {item.actionable ? item.alert_type.replace(/_/g," ") + " draft" : "Resolved refill · History"} · {item.recipient_name}
                  </span>
                  <span style={{ fontSize: "0.85rem", color: "#374151", fontWeight: 600 }}>
                    {new Date(item.created_at).toLocaleString()}
                  </span>
                </div>
                <div style={{ fontSize: "1.08rem", fontWeight: 700 }}>{item.current_message || item.message}</div>
                {!item.actionable && <p>पुराना रिकॉर्ड • Historical stock reading</p>}
                {item.actionable && <a
                  href={item.current_wa_link || item.wa_link}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="btn btn-success"
                >
                  <ExternalLink size={20} />
                  <span>WhatsApp खोलें • Review in WhatsApp</span>
                </a>}
              </div>
            ))}
          </div>
        )}
      </div>

      <details className="card family-history" style={{ display: "grid", gap: 10 }}>
        <summary><ShieldCheck size={24}/> दवा और आवाज़ का रिकॉर्ड • Activity history ({auditLogs.length})</summary>
        {auditLogs.length === 0 ? (
          <div style={{ padding: 14, background: "#f3f4f6", borderRadius: 12 }}>
            अभी कोई रिकॉर्ड नहीं है • No events recorded yet.
          </div>
        ) : (
          <div className="timeline audit">
            {auditLogs.map((log) => (
              <div
                key={log.id}
                style={{
                  padding: 12,
                  borderRadius: 12,
                  background: "#ffffff",
                  border: "1.5px solid #d1d5db",
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 6 }}>
                  <strong className="audit-label">{log.status === "taken" ? <CheckCircle2/> : log.status === "refill" ? <TriangleAlert/> : <Activity/>}
                    {log.event_type.replace(/_/g," ")} {log.medicine_name ? `• ${log.medicine_name}` : ""}{" "}
                    {log.status ? `(${log.status})` : ""}
                  </strong>
                  <span style={{ fontSize: "0.85rem", color: "#4b5563" }}>
                    {new Date(log.created_at).toLocaleString()}
                  </span>
                </div>
                {log.words_heard && (
                  <div style={{ fontSize: "0.95rem", color: "#1f2937", marginTop: 4 }}>
                    सुना गया • Words Heard: "{log.words_heard}"
                  </div>
                )}
                {log.reply_text && (
                  <div style={{ fontSize: "0.92rem", color: "#0f5c54", marginTop: 2 }}>
                    जवाब • Reply: {log.reply_text}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </details>
      </div>
    </div>
  );
};
