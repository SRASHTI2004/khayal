import React from "react";
import { BarChart3, Calendar, HeartHandshake, Home, Pill } from "lucide-react";
import type { TabId } from "../types";

interface BottomNavProps {
  activeTab: TabId;
  onSelect: (tab: TabId) => void;
  dueCount: number;
  outboxCount: number;
}

export const BottomNav: React.FC<BottomNavProps> = ({
  activeTab,
  onSelect,
  dueCount,
  outboxCount,
}) => {
  const items: Array<{ id: TabId; hi: string; en: string; icon: React.ReactNode; badge?: number }> = [
    { id: "home", hi: "होम", en: "Home", icon: <Home size={24} /> },
    { id: "today", hi: "आज", en: "Today", icon: <Pill size={24} />, badge: dueCount || undefined },
    { id: "schedule", hi: "दवाइयाँ", en: "Schedule", icon: <Calendar size={24} /> },
    { id: "family", hi: "परिवार", en: "Family", icon: <HeartHandshake size={24} />, badge: outboxCount || undefined },
    { id: "summary", hi: "सारांश", en: "Summary", icon: <BarChart3 size={24} /> },
  ];

  return (
    <nav className="bottom-nav" aria-label="Main Navigation">
      {items.map((item) => {
        const isActive = activeTab === item.id;
        return (
          <button
            key={item.id}
            type="button"
            className={`nav-item ${isActive ? "active" : ""}`}
            onClick={() => onSelect(item.id)}
            aria-current={isActive ? "page" : undefined}
          >
            <div style={{ position: "relative" }}>
              {item.icon}
              {item.badge ? (
                <span
                  style={{
                    position: "absolute",
                    top: -6,
                    right: -12,
                    background: "#b91c1c",
                    color: "#fff",
                    borderRadius: 999,
                    fontSize: "0.7rem",
                    fontWeight: 800,
                    padding: "1px 6px",
                  }}
                >
                  {item.badge}
                </span>
              ) : null}
            </div>
            <span style={{ fontSize: "0.78rem", lineHeight: 1.1 }}>{item.hi}</span>
            <span style={{ fontSize: "0.7rem", fontWeight: 600 }}>{item.en}</span>
          </button>
        );
      })}
    </nav>
  );
};
