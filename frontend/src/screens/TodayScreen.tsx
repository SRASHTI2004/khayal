import { Pill, Check, CircleMinus, Clock, Moon, Sun, Sunrise, TriangleAlert, Volume2, X } from "lucide-react";
import type { DoseEvent } from "../types";
import { formatFoodLabel, formatStatusLabel, formatTimeDisplay } from "../utils/i18n";
import { ProgressRing } from "../components/ProgressRing";

const groups = [
  {hi:"सुबह", en:"Morning", icon:Sunrise, from:0, to:12},
  {hi:"दोपहर", en:"Afternoon", icon:Sun, from:12, to:18},
  {hi:"शाम", en:"Evening", icon:Sun, from:18, to:21},
  {hi:"रात", en:"Night", icon:Moon, from:21, to:24},
];

export function TodayScreen({events,onDoseAction,onReadAloud}: {
  events:DoseEvent[]; onDoseAction:(id:number,action:"taken"|"snooze"|"skip")=>void; onReadAloud:()=>void;
}) {
  const taken = events.filter(e => e.status === "taken").length;
  return <div className="stack">
    <header className="page-head"><div><div className="eyebrow">आज की दवाइयाँ</div><h1>Today's medicine intake</h1>
      <p>{taken} of {events.length} doses taken</p></div>
      <ProgressRing value={events.length ? 100*taken/events.length : 0} label={`${taken}/${events.length}`}/>
      <button className="btn btn-outline" onClick={onReadAloud}><Volume2/> सुनें • Read aloud</button>
    </header>
    {!events.length && <p className="card">आज कोई दवा तय नहीं है • Add a medicine in Schedule or load Demo Data.</p>}
    {groups.map(({hi,en,icon: Icon,from,to}) => {
      const doses = events.filter(e => +e.scheduled_time.slice(0,2) >= from && +e.scheduled_time.slice(0,2) < to)
        .sort((a, b) => a.scheduled_time.localeCompare(b.scheduled_time));
      return !!doses.length && <section key={en}><h2 className="period"><Icon /> {hi} · {en}</h2>
        <div className="dose-grid">{doses.map(ev => {
          const st = formatStatusLabel(ev.status);
          const StatusIcon = ev.status === "taken" ? Check : ev.status === "missed" ? TriangleAlert : ev.status === "skipped" ? CircleMinus : Clock;
          return <article className="card dose-card" data-status={ev.status} key={ev.id}>
            <div className="row between"><strong className="dose-time">{formatTimeDisplay(ev.scheduled_time)}</strong>
              <span className={`badge ${st.cls}`}><StatusIcon/>{st.hi} · {st.en}</span></div>
            <div className="medicine-line"><div className="strip-slot">{ev.photo ? <img src={ev.photo} alt={ev.medicine_name+" strip"}/> : <Pill aria-hidden="true" />}</div>
              <div><h3>{ev.medicine_name} {ev.strength}</h3><p>{ev.dose} {ev.dose_unit}</p></div></div>
            <p>{formatFoodLabel(ev.food_instruction)}</p>
            {ev.words_heard && <p>सुना गया • Heard “{ev.words_heard}”</p>}
            {["pending","due","snoozed"].includes(ev.status) && <div className="dose-actions">
              <button className="btn btn-primary" onClick={() => onDoseAction(ev.id,"taken")}><Check/>ले ली • Taken</button>
              <button className="btn btn-soft" onClick={() => onDoseAction(ev.id,"snooze")}><Clock/>बाद में • Later</button>
              <button className="btn btn-outline" onClick={() => onDoseAction(ev.id,"skip")}><X/>छोड़ें • Skip</button>
            </div>}
          </article>;
        })}</div>
      </section>;
    })}
  </div>;
}
