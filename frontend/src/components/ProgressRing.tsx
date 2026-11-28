export function ProgressRing({value, label}: {value: number; label: string}) {
  const filled = Math.max(0, Math.min(100, value));
  return <div className="progress-ring" style={{background: `conic-gradient(var(--primary) ${filled}%, #adccbe 0)`}}>
    <strong>{label}</strong>
  </div>;
}
