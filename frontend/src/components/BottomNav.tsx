import { Home, Pill, CalendarDays, HeartHandshake, ChartNoAxesColumn } from "lucide-react";
import type { TabId } from "../types";

const items = [
  {id:"home", hi:"घर", en:"Home", icon:Home},
  {id:"today", hi:"आज", en:"Today", icon:Pill},
  {id:"schedule", hi:"दवा", en:"Schedule", short:"Meds", icon:CalendarDays},
  {id:"family", hi:"परिवार", en:"Family", icon:HeartHandshake},
  {id:"summary", hi:"सप्ताह", en:"Summary", short:"Week", icon:ChartNoAxesColumn},
] as const;

export function BottomNav({activeTab,onSelect,dueCount,outboxCount}: {
  activeTab: TabId; onSelect: (tab: TabId) => void; dueCount: number; outboxCount: number;
}) {
  return <nav className="bottom-nav" aria-label="मुख्य मेनू • Main navigation"><div className="nav-inner">
    {items.map(item => {
      const {id, hi, en, icon: Icon} = item;
      const count = id === "today" ? dueCount : id === "family" ? outboxCount : 0;
      return <button key={id} className="nav-item" aria-current={activeTab === id ? "page" : undefined}
        aria-label={`${hi} • ${en}${count ? " (" + count + ")" : ""}`} onClick={() => {onSelect(id); window.scrollTo(0,0);}}>
        <span className="nav-icon"><Icon />{count > 0 && <b>{count}</b>}</span>
        <span>{hi}</span><span className="nav-long">{en}</span>
        <span className="nav-short">{"short" in item ? item.short : en}</span>
      </button>;
    })}
  </div></nav>;
}
