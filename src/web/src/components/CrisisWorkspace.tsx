import { useEffect, useMemo, useState } from "react";
import { Button } from "./Button";
import { CoverageRace } from "./Charts";
import { EmptyState } from "./Valuation";

export type ReplayPoint = { date: string; split: number; tracker: number };

export function CrisisWorkspace({ points = [], target = 0, shockDate = "" }: { points?: readonly ReplayPoint[]; target?: number; shockDate?: string }) {
  const [frame, setFrame] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState<1 | 2 | 4>(1);
  const visiblePoints = useMemo(() => points.slice(0, frame || (playing ? 0 : points.length)), [frame, playing, points]);

  useEffect(() => {
    if (!playing || frame >= points.length) return;
    let previous = performance.now();
    let request = 0;
    const tick = (now: number) => {
      if (now - previous >= 240 / speed) {
        previous = now;
        setFrame((value) => Math.min(value + 1, points.length));
      }
      request = requestAnimationFrame(tick);
    };
    request = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(request);
  }, [frame, playing, points.length, speed]);

  if (!points.length) return <EmptyState title="Crisis replay unavailable" body="Coverage, width and recovery frames will appear when the crisis replay endpoint is connected." />;
  const currentFrame = frame === 0 && !playing ? points.length : frame;
  return <section className="crisis-workspace" data-tour="crisis-race">
    <div className="panel card"><div className="replay-heading"><div><h2>Coverage race</h2><p>Fixed interval versus the adaptive tracker.</p></div><div className="replay-controls"><Button onClick={() => { setPlaying(!playing); if (frame >= points.length) setFrame(0); }}>{playing ? "Pause" : "Play"}</Button><Button onClick={() => setFrame(0)}>Reset</Button><label>Speed <select value={speed} onChange={(event) => setSpeed(Number(event.target.value) as 1 | 2 | 4)}><option value={1}>1×</option><option value={2}>2×</option><option value={4}>4×</option></select></label></div></div><CoverageRace points={visiblePoints} target={target} shockDate={shockDate} /><input type="range" min={0} max={points.length} value={currentFrame} onChange={(event) => { setPlaying(false); setFrame(Number(event.target.value)); }} aria-label="Replay position" /></div>
    <p className="replay-caption" aria-live="polite">{currentFrame === points.length ? "Replay complete." : `Frame ${currentFrame} of ${points.length}.`}</p>
  </section>;
}
