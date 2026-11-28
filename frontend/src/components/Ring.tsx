import type { CSSProperties } from "react";

export function Ring({value, label}: {value: number; label: string}) {
  return <div className="ring" style={{"--progress": Math.min(100, Math.max(0,value)) + "%"} as CSSProperties}>
    <strong>{label}</strong>
  </div>;
}
