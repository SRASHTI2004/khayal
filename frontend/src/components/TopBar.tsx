import React, { useEffect, useState } from "react";
import { Clock, Play, Sparkles, Volume2, RotateCcw } from "lucide-react";
import type { UserProfile } from "../types";

interface TopBarProps {
  profile: UserProfile | null;
  effectiveNow: string;
  demoRunning: boolean;
  demoStepLabel: string;
  onLoadDemo: () => void;
  onToggleDemoClock: () => void;
  onAdvanceMinutes: (minutes: number) => void;
  onJumpSunday: () => void;
  onRunOneMinuteDemo: () => void;
  onToggleLanguage: (lang: "hi" | "en") => void;
}

export const TopBar: React.FC<TopBarProps> = ({
  profile,
  effectiveNow,
  demoRunning,
  demoStepLabel,
  onLoadDemo,
  onToggleDemoClock,
  onAdvanceMinutes,
  onJumpSunday,
  onRunOneMinuteDemo,
  onToggleLanguage,
}) => {
  const [showDemoPanel, setShowDemoPanel] = useState(false);

  const [realNow, setRealNow] = useState(() => new Date());
  useEffect(() => {
    const timer = window.setInterval(() => setRealNow(new Date()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  const instant = profile?.demo_clock_enabled && effectiveNow ? new Date(effectiveNow + "+05:30") : realNow;
  const formattedClock = instant.toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata", hour: "2-digit", minute: "2-digit" });

  return (
    <header style={{ background: "#ffffff", borderBottom: "3px solid #111827", position: "sticky", top: 0, zIndex: 30 }}>
      <div className="container" style={{ paddingTop: 10, paddingBottom: 10 }}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 10, flexWrap: "wrap" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <div
              style={{
                width: 44,
                height: 44,
                borderRadius: 12,
                background: "#0f5c54",
                color: "#fff",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                fontWeight: 800,
                fontSize: "1.3rem",
              }}
              aria-hidden="true"
            >
              ख़
            </div>
            <div>
              <div style={{ fontWeight: 800, fontSize: "1.25rem", lineHeight: 1.1 }}>
                ख़याल • Khayal
              </div>
              <div style={{ fontSize: "0.85rem", color: "#374151", fontWeight: 600 }}>
                {profile ? `${profile.name} (${profile.age})` : "Loading..."} • {formattedClock} IST
                {profile?.demo_clock_enabled && <span className="badge badge-due"><Clock /> Demo clock on</span>}
              </div>
            </div>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
            <button
              type="button"
              className="btn btn-soft"
              style={{ minHeight: 44, padding: "6px 12px", fontSize: "0.9rem" }}
              onClick={() => onToggleLanguage(profile?.preferred_language === "en" ? "hi" : "en")}
            >
              <Volume2 size={18} />
              <span>{profile?.preferred_language === "en" ? "English • हिंदी चुनें" : "हिंदी • Switch EN"}</span>
            </button>

            <button
              type="button"
              className="btn btn-amber"
              style={{ minHeight: 44, padding: "6px 12px", fontSize: "0.9rem" }}
              onClick={onLoadDemo}
            >
              <Sparkles size={18} />
              <span>डेमो डेटा • Try with Demo Data</span>
            </button>

            <button
              type="button"
              className={`btn ${showDemoPanel || demoRunning ? "btn-primary" : "btn-outline"}`}
              style={{ minHeight: 44, padding: "6px 12px", fontSize: "0.9rem" }}
              onClick={() => setShowDemoPanel((s) => !s)}
            >
              <Clock size={18} />
              <span>डेमो घड़ी • Demo Clock</span>
            </button>
          </div>
        </div>

        {profile && !profile.ai_enabled && (
          <div
            style={{
              marginTop: 8,
              padding: "6px 12px",
              borderRadius: 10,
              background: "#fef3c7",
              border: "1.5px solid #d97706",
              fontSize: "0.85rem",
              fontWeight: 600,
              color: "#78350f",
            }}
          >
            AI key is not set (GEMINI_API_KEY missing) — running offline rule-based voice parser.
          </div>
        )}

        {(showDemoPanel || demoRunning) && (
          <div
            style={{
              marginTop: 10,
              padding: 12,
              borderRadius: 14,
              background: "#f6efe0",
              border: "2px solid #0f5c54",
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}>
              <div>
                <strong>डेमो घड़ी • Demo Clock:</strong>{" "}
                <span>{effectiveNow ? new Date(effectiveNow).toLocaleString() : "Live"}</span>
                {demoStepLabel && (
                  <div style={{ color: "#991b1b", fontWeight: 700, marginTop: 4 }}>{demoStepLabel}</div>
                )}
              </div>
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                <button
                  type="button"
                  className="btn btn-primary"
                  style={{ minHeight: 44, padding: "6px 14px", fontSize: "0.9rem" }}
                  onClick={onRunOneMinuteDemo}
                  disabled={demoRunning}
                >
                  <Play size={16} />
                  <span>{demoRunning ? "चल रहा है • Running..." : "1 मिनट डेमो • Run 1-Min Alert Cycle"}</span>
                </button>
                <button
                  type="button"
                  className="btn btn-outline"
                  style={{ minHeight: 44, padding: "6px 12px", fontSize: "0.9rem" }}
                  onClick={() => onAdvanceMinutes(2)}
                >
                  +2m (Louder)
                </button>
                <button
                  type="button"
                  className="btn btn-outline"
                  style={{ minHeight: 44, padding: "6px 12px", fontSize: "0.9rem" }}
                  onClick={() => onAdvanceMinutes(15)}
                >
                  +15m (Repeat)
                </button>
                <button
                  type="button"
                  className="btn btn-outline"
                  style={{ minHeight: 44, padding: "6px 12px", fontSize: "0.9rem" }}
                  onClick={() => onAdvanceMinutes(60)}
                >
                  +60m (Family Alert)
                </button>
                <button
                  type="button"
                  className="btn btn-outline"
                  style={{ minHeight: 44, padding: "6px 12px", fontSize: "0.9rem" }}
                  onClick={onJumpSunday}
                >
                  रविवार • Sunday Summary
                </button>
                <button
                  type="button"
                  className="btn btn-soft"
                  style={{ minHeight: 44, padding: "6px 12px", fontSize: "0.9rem" }}
                  onClick={onToggleDemoClock}
                >
                  <RotateCcw size={16} />
                  <span>{profile?.demo_clock_enabled ? "Live Time" : "Enable Demo"}</span>
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </header>
  );
};
