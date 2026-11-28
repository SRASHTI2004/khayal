import React, { useState } from "react";
import { AlertTriangle, CheckCircle2, Camera, Plus, Trash2, Volume2 } from "lucide-react";
import type { Medicine } from "../types";
import { formatFoodLabel, formatTimeDisplay } from "../utils/i18n";

interface ScheduleScreenProps {
  medicines: Medicine[];
  onAddMedicine: (data: {
    name: string;
    strength: string;
    dose: number;
    times: string[];
    food_instruction: string;
    stock_count: number;
    aliases: string;
  }) => Promise<void>;
  onUpdateStock: (id: number, stockCount: number) => Promise<void>;
  onDeleteMedicine: (id: number) => Promise<void>;
  onOpenStripCamera: (medicineId: number, medicineName: string) => void;
  onReadAloud: () => void;
}

export const ScheduleScreen: React.FC<ScheduleScreenProps> = ({
  medicines,
  onAddMedicine,
  onUpdateStock,
  onDeleteMedicine,
  onOpenStripCamera,
  onReadAloud,
}) => {
  const [showAdd, setShowAdd] = useState(false);
  const [name, setName] = useState("");
  const [strength, setStrength] = useState("");
  const [dose, setDose] = useState("");
  const [timesText, setTimesText] = useState("");
  const [food, setFood] = useState("");
  const [stock, setStock] = useState("");
  const [aliases, setAliases] = useState("");
  const [formError, setFormError] = useState("");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const timePattern = /^(?:[01]\d|2[0-3]):[0-5]\d$/;
    const times = timesText
      .split(",")
      .map((t) => t.trim())
      .filter(Boolean);
    if (!name.trim() || !strength.trim() || !dose || !food || stock === "" || times.length === 0) {
      setFormError("Enter the medicine name, strength, dose, exact time, food instruction, and current stock.");
      return;
    }
    if (!times.every((time) => timePattern.test(time))) {
      setFormError("Enter each schedule time as HH:MM (for example, 08:30, 20:30).");
      return;
    }
    setFormError("");
    await onAddMedicine({
      name: name.trim(),
      strength: strength.trim(),
      dose: Number(dose),
      times,
      food_instruction: food,
      stock_count: Number(stock),
      aliases: aliases.trim(),
    });
    setName("");
    setStrength("");
    setDose("");
    setTimesText("");
    setFood("");
    setStock("");
    setAliases("");
    setShowAdd(false);
  };

  return (
    <div style={{ display: "grid", gap: 14 }}>
      <header className="page-head">
        <div>
          <div className="eyebrow">दवाइयों की समय-सारणी</div><h1>Medicine schedule</h1>
          <div style={{ color: "#374151", fontWeight: 600 }}>
            {medicines.length} सेव दवाइयाँ • Saved Medicines
          </div>
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button type="button" className="btn btn-soft" onClick={onReadAloud}>
            <Volume2 size={20} />
            <span>सुनें • Speak</span>
          </button>
          <button type="button" className="btn btn-primary" onClick={() => setShowAdd((s) => !s)}>
            <Plus size={20} />
            <div className="bilingual-btn">
              <span className="bilingual-hi">नई दवाई जोड़ें</span>
              <span className="bilingual-en">Add Medicine</span>
            </div>
          </button>
        </div>
      </header>

      {formError && <p role="alert" className="card error">{formError}</p>}
      {showAdd && (
        <form onSubmit={evt => handleSubmit(evt).catch(() => setFormError("सेव नहीं हुआ • Could not save medicine."))} className="card" style={{ display: "grid", gap: 12, borderColor: "#0f5c54" }}>

          <h3 style={{ margin: 0 }}>नई दवाई • New Medicine</h3>
          <div className="desktop-grid-2" style={{ display: "grid", gap: 10 }}>
            <input
              required
              aria-label="दवाई का नाम • Name (e.g. Telma)"
              placeholder="दवाई का नाम • Name (e.g. Telma)"
              value={name}
              onChange={(e) => setName(e.target.value)}
              style={{ minHeight: 48, padding: 10, borderRadius: 10, border: "2px solid #9ca3af", fontSize: "1rem" }}
            />
            <input
              aria-label="ताकत • Strength (e.g. 40)"
              placeholder="ताकत • Strength (e.g. 40)"
              value={strength}
              required
              onChange={(e) => setStrength(e.target.value)}
              style={{ minHeight: 48, padding: 10, borderRadius: 10, border: "2px solid #9ca3af", fontSize: "1rem" }}
            />
            <input
              type="number"
              min={1}
              max={6}
              required
              aria-label="खुराक • Tablets per dose"
              placeholder="खुराक • Tablets per dose"
              value={dose}
              onChange={(e) => setDose(e.target.value)}
              style={{ minHeight: 48, padding: 10, borderRadius: 10, border: "2px solid #9ca3af", fontSize: "1rem" }}
            />
            <input
              aria-label="समय • Times (e.g. 08:30, 20:30)"
              placeholder="समय • Times (e.g. 08:30, 20:30)"
              value={timesText}
              required
              onChange={(e) => setTimesText(e.target.value)}
              style={{ minHeight: 48, padding: 10, borderRadius: 10, border: "2px solid #9ca3af", fontSize: "1rem" }}
            />
            <select aria-label="खाने का निर्देश • Food instruction"
              value={food}
              required
              onChange={(e) => setFood(e.target.value)}
              style={{ minHeight: 48, padding: 10, borderRadius: 10, border: "2px solid #9ca3af", fontSize: "1rem" }}
            >
              <option value="">Select food instruction</option>
              <option value="before breakfast">Before Breakfast • नाश्ते से पहले</option>
              <option value="after breakfast">After Breakfast • नाश्ते के बाद</option>
              <option value="before meals">Before Meals • खाने से पहले</option>
              <option value="after meals">After Meals • खाने के बाद</option>
              <option value="after dinner">After Dinner • रात के खाने के बाद</option>
            </select>
            <input
              type="number"
              min={0}
              aria-label="बची गोलियाँ • Tablets in stock"
              placeholder="बची गोलियाँ • Tablets in stock"
              value={stock}
              required
              onChange={(e) => setStock(e.target.value)}
              style={{ minHeight: 48, padding: 10, borderRadius: 10, border: "2px solid #9ca3af", fontSize: "1rem" }}
            />
          </div>
          <input
            aria-label="पहचान शब्द • Voice hints (e.g. bp, sugar, thyroid)"
              placeholder="पहचान शब्द • Voice hints (e.g. bp, sugar, thyroid)"
            value={aliases}
            onChange={(e) => setAliases(e.target.value)}
            style={{ minHeight: 48, padding: 10, borderRadius: 10, border: "2px solid #9ca3af", fontSize: "1rem" }}
          />
          <button type="submit" className="btn btn-success">
            <span>सेव करें • Save Medicine</span>
          </button>
        </form>
      )}

      {!medicines.length && <p className="card">अभी कोई दवा नहीं • Add your first medicine above.</p>}
      <div className="timeline">
        {[...medicines].sort((a,b) => ([...a.times].sort()[0] || "").localeCompare([...b.times].sort()[0] || "")).map((med) => (
          <div key={med.id} className="card" style={{ display: "grid", gap: 10 }}>
            <div className="row between">
              <div>
                <h3 style={{ margin: 0, fontSize: "1.4rem", color: "#0f5c54" }}>
                  {med.name} {med.strength}
                </h3>
                <div style={{ fontWeight: 700 }}>
                  {med.dose} {med.dose_unit} • {med.times.map(formatTimeDisplay).join(", ")}
                </div>
                <div style={{ color: "#374151", fontWeight: 600 }}>
                  {formatFoodLabel(med.food_instruction)}
                </div>
              </div>
              <button
                type="button"
                className="btn btn-soft"
                style={{ minHeight: 40, padding: "6px 10px" }}
                onClick={() => onDeleteMedicine(med.id).catch(() => setFormError("दवा हटाई नहीं गई • Delete failed."))}
                aria-label={`Delete ${med.name}`}
              >
                <Trash2 size={18} /> हटाएँ • Delete
              </button>
            </div>

            {med.photo && (
              <img
                src={med.photo}
                alt={`${med.name} strip`}
                style={{ width: "100%", maxHeight: 130, objectFit: "cover", borderRadius: 10 }}
              />
            )}

            <div
              style={{
                padding: "10px 12px",
                borderRadius: 12,
                background: med.low_stock ? "#fee2e2" : "#f3f4f6",
                border: `1.5px solid ${med.low_stock ? "#b91c1c" : "#d1d5db"}`,
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                flexWrap: "wrap",
                gap: 8,
              }}
            >
              <div className="stock-meter" aria-hidden="true"><i style={{width: `${Math.min(100,med.days_left / 30 * 100)}%`, background: med.low_stock ? "var(--danger)" : "var(--primary)"}} /></div>
              <div style={{ fontWeight: 700, color: med.low_stock ? "#991b1b" : "#111827" }}>
                {med.low_stock ? <AlertTriangle /> : <CheckCircle2 />} {med.low_stock ? "कम स्टॉक • Low stock" : "पर्याप्त • In stock"}<br/>
                स्टॉक: {med.stock_count} गोलियाँ  · {med.days_left} दिन • days left
              </div>
              <div className="row">
                <button
                  type="button"
                  className="btn btn-soft"
                  style={{ minHeight: 38, padding: "4px 10px", fontSize: "0.85rem" }}
                  onClick={() => onUpdateStock(med.id, med.stock_count + 10).catch(() => setFormError("स्टॉक अपडेट नहीं हुआ • Stock update failed."))}
                >
                  +10 पत्ता • Refill
                </button>
                <button
                  type="button"
                  className="btn btn-soft"
                  style={{ minHeight: 38, padding: "4px 10px", fontSize: "0.85rem" }}
                  onClick={() => onUpdateStock(med.id, 3).catch(() => setFormError("स्टॉक अपडेट नहीं हुआ • Stock update failed."))}
                >
                  3 बची • Test Low
                </button>
              </div>
            </div>

            <button
              type="button"
              className="btn btn-outline"
              onClick={() => onOpenStripCamera(med.id, med.name)}
            >
              <Camera size={20} />
              <span>पत्ता फोटो जोड़ें/बदलें • Strip Photo</span>
            </button>
          </div>
        ))}
      </div>
    </div>
  );
};
