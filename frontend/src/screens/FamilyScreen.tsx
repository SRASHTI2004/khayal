import React, { useEffect, useState } from "react";
import { ExternalLink, MessageCircle, Save, ShieldCheck, Volume2 } from "lucide-react";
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
  const [name, setName] = useState(contact?.name || "Rahul");
  const [relation, setRelation] = useState(contact?.relation || "Son");
  const [phone, setPhone] = useState(contact?.phone || "+91 9876543210");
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
    await onSaveContact({ name, relation, phone, is_primary: true });
    setSavedToast(true);
    setTimeout(() => setSavedToast(false), 2000);
  };

  return (
    <div style={{ display: "grid", gap: 16 }}>
      <div className="card" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
        <div>
          <h2 style={{ margin: 0, fontSize: "1.5rem" }}>परिवार आउटबॉक्स और ऑडिट लॉग • Family & Audit Log</h2>
          <div style={{ color: "#374151", fontWeight: 600 }}>
            WhatsApp अलर्ट और आवाज़ का पूरा रिकॉर्ड • Simulated Outbox + Audit Trail
          </div>
        </div>
        <button type="button" className="btn btn-primary" onClick={onReadAloud}>
          <Volume2 size={20} />
          <span>सुनें • Read Outbox</span>
        </button>
      </div>

      {/* Family Contact Editor */}
      <form onSubmit={handleSave} className="card" style={{ display: "grid", gap: 10 }}>
        <h3 style={{ margin: 0 }}>प्राथमिक परिवार संपर्क • Family Contact</h3>
        <div className="desktop-grid-2" style={{ display: "grid", gap: 10 }}>
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="नाम • Contact Name"
            style={{ minHeight: 48, padding: 10, borderRadius: 10, border: "2px solid #9ca3af", fontSize: "1rem" }}
          />
          <input
            value={relation}
            onChange={(e) => setRelation(e.target.value)}
            placeholder="रिश्ता • Relation (Son / Daughter)"
            style={{ minHeight: 48, padding: 10, borderRadius: 10, border: "2px solid #9ca3af", fontSize: "1rem" }}
          />
          <input
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            placeholder="फ़ोन • WhatsApp Number (+91...)"
            style={{ minHeight: 48, padding: 10, borderRadius: 10, border: "2px solid #9ca3af", fontSize: "1rem" }}
          />
          <button type="submit" className="btn btn-primary">
            <Save size={20} />
            <span>{savedToast ? "सेव हो गया! • Saved!" : "संपर्क सेव करें • Save Contact"}</span>
          </button>
        </div>
      </form>

      {/* Family Outbox (Simulated WhatsApp Alerts) */}
      <div className="card" style={{ display: "grid", gap: 12 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <MessageCircle size={24} color="#15803d" />
          <h3 style={{ margin: 0, fontSize: "1.3rem" }}>
            परिवार आउटबॉक्स • Family Outbox ({outbox.length})
          </h3>
        </div>
        <div style={{ fontSize: "0.9rem", color: "#374151" }}>
          संदेश अपने आप नहीं भेजे जाते — नीचे दिए बटन से WhatsApp (wa.me) में खोल सकते हैं।
        </div>
        {outbox.length === 0 ? (
          <div style={{ padding: 14, background: "#f3f4f6", borderRadius: 12, fontWeight: 600 }}>
            अभी कोई अलर्ट नहीं है • No alerts in outbox yet.
          </div>
        ) : (
          <div style={{ display: "grid", gap: 10 }}>
            {outbox.map((item) => (
              <div
                key={item.id}
                style={{
                  padding: 14,
                  borderRadius: 14,
                  background: "#f0fdf4",
                  border: "2px solid #15803d",
                  display: "grid",
                  gap: 8,
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 6 }}>
                  <span className="badge badge-taken">
                    {item.alert_type.toUpperCase()} → {item.recipient_name}
                  </span>
                  <span style={{ fontSize: "0.85rem", color: "#374151", fontWeight: 600 }}>
                    {new Date(item.created_at).toLocaleString()}
                  </span>
                </div>
                <div style={{ fontSize: "1.08rem", fontWeight: 700 }}>{item.message}</div>
                <a
                  href={item.wa_link}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="btn btn-success"
                >
                  <ExternalLink size={20} />
                  <span>WhatsApp खोलें • Open wa.me Link</span>
                </a>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Audit Log */}
      <div className="card" style={{ display: "grid", gap: 10 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <ShieldCheck size={24} color="#0f5c54" />
          <h3 style={{ margin: 0, fontSize: "1.3rem" }}>
            ऑडिट लॉग • Family Audit Log ({auditLogs.length})
          </h3>
        </div>
        {auditLogs.length === 0 ? (
          <div style={{ padding: 14, background: "#f3f4f6", borderRadius: 12 }}>
            अभी कोई रिकॉर्ड नहीं है • No events recorded yet.
          </div>
        ) : (
          <div style={{ display: "grid", gap: 8 }}>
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
                  <strong>
                    {log.event_type} {log.medicine_name ? `• ${log.medicine_name}` : ""}{" "}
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
      </div>
    </div>
  );
};
