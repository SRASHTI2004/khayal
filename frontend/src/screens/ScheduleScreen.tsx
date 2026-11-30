import React, { useState } from "react";
import { AlertTriangle, CheckCircle2, Camera, Mic, Pencil, Pill, Plus, Trash2, Volume2 } from "lucide-react";
import type { Medicine } from "../types";
import { formatFoodLabel, formatTimeDisplay } from "../utils/i18n";

type MedicineDetails = Pick<Medicine, "name" | "strength" | "dose" | "times" | "food_instruction" | "stock_count" | "aliases">;

interface ScheduleScreenProps {
  medicines: Medicine[];
  demoMode: boolean;
  onVoiceSetup: () => void;
  onAddMedicine: (data: MedicineDetails) => Promise<void>;
  onEditMedicine: (id: number, data: Partial<MedicineDetails>) => Promise<void>;
  onUpdateStock: (id: number, stockCount: number) => Promise<void>;
  onDeleteMedicine: (id: number) => Promise<void>;
  onOpenStripCamera: (medicineId: number, medicineName: string) => void;
  onReadAloud: () => void;
}

const foodOptions = ["before breakfast", "after breakfast", "before meals", "after meals", "after dinner"];

export function ScheduleScreen({
  medicines, demoMode, onVoiceSetup, onAddMedicine, onEditMedicine, onUpdateStock,
  onDeleteMedicine, onOpenStripCamera, onReadAloud,
}: ScheduleScreenProps) {
  const [editing, setEditing] = useState<Medicine | "new" | null>(null);
  const [formError, setFormError] = useState("");
  const [busy, setBusy] = useState(false);
  const [deleting, setDeleting] = useState<number | null>(null);
  const saved = editing && editing !== "new" ? editing : null;

  const run = async (action: () => Promise<void>) => {
    if (busy) return;
    setBusy(true);
    setFormError("");
    try { await action(); } catch {
      setFormError("बदलाव सेव नहीं हुआ • Check the details and try again.");
    } finally { setBusy(false); }
  };

  const openForm = (medicine: Medicine | "new") => {
    setEditing(medicine);
    setFormError("");
    setDeleting(null);
    window.requestAnimationFrame(() => document.getElementById("medicine-name")?.focus());
  };

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const field = (name: string) => String(fields.get(name) ?? "").trim();
    const times = field("times").split(",").map(t => t.trim());
    if (times.some(t => !/^(?:[01]\d|2[0-3]):[0-5]\d$/.test(t)) || new Set(times).size !== times.length) {
      setFormError("Enter each time once in HH:MM format, for example 08:30, 20:30.");
      return;
    }
    const details = {
      name: field("name"), strength: field("strength"), dose: Number(field("dose")),
      times, food_instruction: field("food"), stock_count: Number(field("stock")), aliases: field("aliases"),
    };
    if (!details.name || !details.strength || !details.food_instruction || !field("stock")) {
      setFormError("दवा की जानकारी पूरी करें • Complete all required medicine details.");
      return;
    }
    await run(async () => {
      if (saved) {
        const changes: Partial<MedicineDetails> = {...details};
        if (details.stock_count === saved.stock_count) delete changes.stock_count;
        if (details.times.join(",") === saved.times.join(",")) delete changes.times;
        await onEditMedicine(saved.id, changes);
      } else {
        await onAddMedicine(details);
      }
      setEditing(null);
    });
  };

  return (
    <div className="stack">
      <header className="page-head">
        <div><div className="eyebrow" lang="hi">दवाइयों की समय-सारणी</div><h1>Medicine schedule</h1>
          <p>{medicines.length} saved {medicines.length === 1 ? "medicine" : "medicines"}</p>
        </div>
        <button type="button" className="btn btn-outline" onClick={onReadAloud}><Volume2/> सुनें • Read aloud</button>
      </header>

      <section className="card schedule-tools">
        <button type="button" className="btn btn-primary" onClick={onVoiceSetup}><Mic/> बोलकर जोड़ें • Add by voice</button>
        <button type="button" className="btn btn-outline" onClick={() => openForm("new")}><Plus/> लिखकर जोड़ें • Add Medicine</button>
      </section>
      {formError && <p role="alert" className="card error">{formError}</p>}
      {editing && (
        <form key={saved?.id ?? "new"} onSubmit={handleSubmit} className="card stack">
          <h2>{saved ? "दवा बदलें • Edit medicine" : "नई दवा • New medicine"}</h2>
          <div className="desktop-grid-2 form-fields">
            <label>दवा का नाम • Medicine name<input id="medicine-name" name="name" defaultValue={saved?.name} required /></label>
            <label>ताकत • Strength<input name="strength" defaultValue={saved?.strength} required /></label>
            <label>खुराक • Tablets per dose<input name="dose" type="number" min="1" max="10" defaultValue={saved?.dose} required /></label>
            <label>समय • Times (HH:MM)<input name="times" defaultValue={saved?.times.join(", ")} placeholder="08:30, 20:30" required /></label>
            <label>खाने का निर्देश • Food instruction
              <select name="food" defaultValue={saved?.food_instruction ?? ""} required>
                <option value="">Select food instruction</option>
                {saved && !foodOptions.includes(saved.food_instruction) && <option>{saved.food_instruction}</option>}
                {foodOptions.map(food => <option key={food} value={food}>{formatFoodLabel(food)}</option>)}
              </select>
            </label>
            <label>बची गोलियाँ • Tablets in stock<input name="stock" type="number" min="0" defaultValue={saved?.stock_count} required /></label>
            <label>पहचान शब्द • Voice hints<input name="aliases" defaultValue={saved?.aliases} placeholder="BP, sugar, thyroid" /></label>
          </div>
          <div className="row">
            <button type="submit" className="btn btn-primary" disabled={busy}>सेव करें • Save Medicine</button>
            <button type="button" className="btn btn-outline" disabled={busy} onClick={() => {setEditing(null); setFormError("");}}>रद्द करें • Cancel</button>
          </div>
        </form>
      )}

      {!medicines.length && <p className="card">अभी कोई दवा नहीं • Add your first medicine by voice or enter it above.</p>}
      <div className="timeline schedule-grid">
        {[...medicines].sort((a,b) => ([...a.times].sort()[0] || "").localeCompare([...b.times].sort()[0] || "")).map(med => (
          <div key={med.id} className="card stack">
            <div className="medicine-line">
              <div className="strip-slot">{med.photo ? <img src={med.photo} alt={med.name + " strip"}/> : <Pill aria-hidden="true" />}</div>
              <div><h2>{med.name} {med.strength}</h2>
                <p>{med.dose} {med.dose_unit} · {med.times.map(formatTimeDisplay).join(", ")}</p>
                <p>{formatFoodLabel(med.food_instruction)}</p>
              </div>
            </div>
            <div className={"stock-panel" + (med.low_stock ? " low" : "")}>
              <strong>{med.low_stock ? <AlertTriangle/> : <CheckCircle2/>} {med.low_stock ? "कम स्टॉक • Low stock" : "स्टॉक है • In stock"}</strong>
              <p>{med.stock_count} tablets · {med.days_left} days left</p>
              <div className="stock-meter" aria-hidden="true"><i style={{width: Math.min(100, med.days_left / 30 * 100) + "%", background: med.low_stock ? "var(--danger)" : "var(--primary)"}} /></div>
              <div className="row">
                <button type="button" className="btn btn-outline" disabled={busy} onClick={() => void run(() => onUpdateStock(med.id, med.stock_count + 10))}>+10 गोलियाँ • Refill</button>
                {demoMode && <button type="button" className="btn btn-outline" disabled={busy} onClick={() => void run(() => onUpdateStock(med.id, 3))}>डेमो • Test Low</button>}
              </div>
            </div>
            <div className="row">
              <button type="button" className="btn btn-soft" disabled={busy} onClick={() => openForm(med)}><Pencil size={18}/> बदलें • Edit</button>
              <button type="button" className="btn btn-outline" onClick={() => onOpenStripCamera(med.id, med.name)}><Camera size={20}/> पत्ता • Strip Photo</button>
              <button type="button" className="btn btn-outline" disabled={busy} onClick={() => setDeleting(med.id)}><Trash2 size={18}/> हटाएँ • Delete</button>
            </div>
            {deleting === med.id && <div className="stack">
              <p>समय-सारणी से हटाएँ? • Remove {med.name} from the schedule?</p>
              <div className="row">
                <button type="button" className="btn btn-danger" disabled={busy} onClick={() => void run(async () => {
                  await onDeleteMedicine(med.id);
                  setDeleting(null);
                  if (saved?.id === med.id) setEditing(null);
                })}>हाँ, हटाएँ • Remove medicine</button>
                <button type="button" className="btn btn-outline" disabled={busy} onClick={() => setDeleting(null)}>रद्द करें • Cancel</button>
              </div>
            </div>}
          </div>
        ))}
      </div>
    </div>
  );
}
