import { useEffect, useRef } from "react";

// Meter the same microphone while recognition is listening. Recognition also
// works on browsers that do not expose a second audio stream for metering.
export function Waveform() {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    let stopped = false;
    let frame = 0;
    let stream: MediaStream | undefined;
    let audio: AudioContext | undefined;
    const meter = async () => {
      if (!navigator.mediaDevices?.getUserMedia) return;
      stream = await navigator.mediaDevices.getUserMedia({audio:true});
      if (stopped) { stream.getTracks().forEach(track => track.stop()); return; }
      audio = new AudioContext();
      const analyser = audio.createAnalyser();
      analyser.fftSize = 256;
      audio.createMediaStreamSource(stream).connect(analyser);
      const samples = new Uint8Array(analyser.frequencyBinCount);
      const ctx = ref.current?.getContext("2d");
      if (!ctx) return;
      const draw = () => {
        analyser.getByteTimeDomainData(samples);
        ctx.clearRect(0,0,256,48);
        ctx.beginPath();
        samples.forEach((v,i) => {const y = 24+(v-128)*0.45; if(i) ctx.lineTo(i*2,y); else ctx.moveTo(0,y);});
        ctx.strokeStyle = "#CDE8DC";
        ctx.lineWidth = 3;
        ctx.stroke();
        frame = requestAnimationFrame(draw);
      };
      draw();
    };
    void meter().catch(() => {});
    return () => { stopped = true; cancelAnimationFrame(frame); stream?.getTracks().forEach(t => t.stop()); void audio?.close(); };
  }, []);
  return <canvas ref={ref} className="waveform" width="256" height="48" aria-hidden="true" />;
}
