import React, { useEffect, useState } from "react";
import { Clock3, FlaskConical, Languages, Leaf, Radio, WifiOff } from "lucide-react";
import type { UserProfile } from "../types";

interface TopBarProps {
  profile: UserProfile | null;
  effectiveNow: string;
  demoRunning: boolean;
  demoStepLabel: string;
  onLoadDemo: () => Promise<void>;
  onToggleDemoClock: () => void;
  onAdvanceMinutes: (minutes: number) => void;
  onJumpSunday: () => void;
  onRunOneMinuteDemo: () => void;
  onTestNoise: () => void;
  onToggleLanguage: (lang: "hi" | "en") => void;
}

export function TopBar(props: TopBarProps) {
  const {profile, effectiveNow, demoRunning} = props;
  const [loadingDemo, setLoadingDemo] = useState(false);
  const loadDemo = async () => {
    setLoadingDemo(true);
    try { await props.onLoadDemo(); } finally { setLoadingDemo(false); }
  };
  const [open, setOpen] = useState(false);
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  const instant = profile?.demo_clock_enabled && effectiveNow ? new Date(effectiveNow + "+05:30") : now;
  const time = instant.toLocaleTimeString("en-IN", {timeZone: "Asia/Kolkata", hour: "2-digit", minute: "2-digit"});
  return <header className="mast"><div className="container">
    <div className="mast-row">
      <div className="wordmark"><span className="brand-mark"><Leaf /></span> ख़याल <span>Khayal</span></div>
      <div className="clock"><Clock3 /> <time>{time} IST</time>
        {profile?.demo_clock_enabled && <span className="badge badge-due"><Radio /> Demo clock on</span>}
      </div>
      <div className="row mast-tools">
        <button className="btn btn-soft" aria-label="भाषा बदलें • Switch language" onClick={() => props.onToggleLanguage(profile?.preferred_language === "en" ? "hi" : "en")}><Languages />{profile?.preferred_language === "en" ? "हिंदी • HI" : "भाषा • EN"}</button>
        <button className="btn btn-outline" aria-label="डेमो • Demo tools" aria-expanded={open || demoRunning} onClick={() => setOpen(!open)}><FlaskConical />डेमो • Demo</button>
      </div>
    </div>
    {(open || demoRunning) && <fieldset disabled={loadingDemo} aria-busy={loadingDemo} className="card demo-tools" aria-label="Demo tools">
      <button className="btn btn-primary" onClick={loadDemo}>{loadingDemo ? "लोड हो रहा है • Loading…" : "डेमो डेटा • Try with Demo Data"}</button>
      <button className="btn btn-soft" onClick={props.onToggleDemoClock}>{profile?.demo_clock_enabled ? "असली समय • Live time" : "डेमो घड़ी • Enable Demo Clock"}</button>
      <button className="btn btn-soft" onClick={props.onTestNoise}>शोर जाँचें • Test Noise</button>
      <button className="btn btn-outline" disabled={demoRunning} onClick={props.onRunOneMinuteDemo}>एक मिनट • Run 1-min alert cycle</button>
      <button className="btn btn-outline" onClick={() => props.onAdvanceMinutes(2)}>+2 मिनट • Louder</button>
      <button className="btn btn-outline" onClick={() => props.onAdvanceMinutes(15)}>+15 मिनट • Repeat</button>
      <button className="btn btn-outline" onClick={() => props.onAdvanceMinutes(60)}>+60 मिनट • Family alert</button>
      <button className="btn btn-outline" onClick={props.onJumpSunday}>रविवार • Sunday summary</button>
      <p><Clock3/> {instant.toLocaleDateString("en-IN",{timeZone:"Asia/Kolkata",dateStyle:"full"})} · {time} IST</p>
      {props.demoStepLabel && <p role="status">{props.demoStepLabel}</p>}
    </fieldset>}
    {profile && !profile.ai_enabled && <div className="offline"><WifiOff /><span>AI key not set</span></div>}
  </div></header>;
}
