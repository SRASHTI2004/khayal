import { Check, CircleMinus, Clock, Send, TriangleAlert, Volume2, X } from "lucide-react";
import type { WeeklySummary } from "../types";
import { ProgressRing } from "../components/ProgressRing";

export function WeeklySummaryScreen({summary:s,onSendSundayAlert,onReadAloud}: {
  summary:WeeklySummary|null; onSendSundayAlert:()=>Promise<void>; onReadAloud:()=>void;
}) {
  if (!s) return <p role="status">लोड हो रहा है • Loading weekly summary…</p>;
  const hasDoses = s.elapsed_count > 0;
  return <div className="stack">
    <header className="page-head"><div><div className="eyebrow">साप्ताहिक सारांश</div><h1>Weekly summary</h1>
      <p>{s.start_date} — {s.end_date}</p></div>
      <button className="btn btn-outline" onClick={onReadAloud}><Volume2/> सुनें • Read aloud</button></header>
    <div className="summary-grid"><section className="card summary-stats">
      <ProgressRing value={hasDoses ? s.adherence_percent : 0} label={hasDoses ? s.adherence_percent+"%" : "—"}/>
      <div><h2>नियमितता • Adherence</h2><p>{hasDoses ? `${s.taken_on_time} of ${s.elapsed_count} doses due so far taken on time (upcoming doses excluded)` : "अभी कोई खुराक देय नहीं • No elapsed doses"}</p></div>
      <div className="row"><span className="badge badge-taken"><Check/>{s.taken_total} Taken</span>
      <span className="badge badge-missed"><X/>{s.missed_count} Missed</span>
      <span className="badge"><CircleMinus/>{s.skipped_count} Skipped</span>
      <span className="badge badge-due"><Clock/>{s.pending_count} Pending</span></div>
    </section><section className="card"><div className="eyebrow">सात दिन</div><h2>Daily record</h2>
      <div className="day-strip">{s.days.map(day => {
        const date = new Date(day.date+"T12:00:00Z");
        const label = day.elapsed ? day.on_time+"/"+day.elapsed : "—";
        return <div key={day.date} aria-label={day.date+" · "+label+" on time"}>
          <span>{date.toLocaleDateString("en-IN",{weekday:"short",timeZone:"UTC"})}</span>
          <div className="chart-track" aria-hidden="true"><i style={{height: day.elapsed ? 100 * day.on_time / day.elapsed + "%" : "0%"}}/></div>
          <b>{label}</b></div>;
      })}</div><p>समय पर / देय • On time / elapsed</p></section></div>
    <section className="card"><div className="eyebrow">रीफिल ज़रूरी</div><h2>Medicines to refill</h2>
      {s.refill_medicines.length ? s.refill_medicines.map(m => <div key={m.id} className="refill-line"><TriangleAlert/><div>
        <strong>{m.name} {m.strength}</strong><p>Low stock · {m.stock_count} tablets · {m.days_left} days left</p></div></div>)
        : <p><Check/> सभी दवाइयाँ पर्याप्त हैं • No refills due.</p>}</section>
    <section className="card stack"><h2>रविवार • Sunday family message</h2><p>{s.summary_text_hi}</p><p>{s.summary_text_en}</p>
      <button className="btn btn-primary" onClick={onSendSundayAlert}><Send/> परिवार का ड्राफ़्ट बनाएँ • Prepare family draft</button></section>
  </div>;
}
