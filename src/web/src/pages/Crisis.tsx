import { Pause, Play, RotateCcw } from "lucide-react";
import { useReducedMotion } from "motion/react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useCrisisRecoveryTolerance, useFixture, type Schema } from "../api/hooks";
import { Button } from "../components/Button";
import { CoverageRace } from "../components/Charts";
import { FixturePanel } from "../components/FixturePanel";
import { lensAxis, RangeLens } from "../components/RangeLens";
import { EmptyState } from "../components/Valuation";
import { bp, count, date, decimal, pct, percentagePoints, rollingCoverageFloor } from "../lib/format";
import { isMissingCrisisReplay, noShock } from "./crisisReplayState";

const speeds = [1, 2, 4] as const;
const frameMs = 85;
type CoverageSeries = "tracker_coverage" | "split_coverage";

function coverageAfterShock(series: Schema["CrisisPoint"][], key: CoverageSeries, floor: number, shock: number) {
  const firstObservation = series.findIndex((point, index) => index >= shock && point[key] !== null);
  const dip = series.findIndex((point, index) => index >= shock && point[key] !== null && point[key] < floor);
  const recovery = dip === -1 ? -1 : series.findIndex((point, index) => index > dip && point[key] !== null && point[key] >= floor);
  return { firstObservation, dip, recovery };
}

function stayedWithinFloor(coverage: ReturnType<typeof coverageAfterShock> | null, frame: number) {
  return coverage && coverage.firstObservation !== -1 && frame >= coverage.firstObservation && coverage.dip === -1;
}

function recoveredTrades(observed: number | null, coverage: ReturnType<typeof coverageAfterShock> | null,
  frame: number, last: number, tolerance: string) {
  if (coverage) {
    if (observed === null && stayedWithinFloor(coverage, frame)) {
      return `Stayed within ${tolerance} of target`;
    }
    if (frame < last && (coverage.recovery === -1 || frame < coverage.recovery)) return "counting…";
  }
  return observed === null ? "No recovery recorded" : `${count(observed)} trades`;
}

function CrisisReplay({ replay, demo, recoveryTolerance }: {
  replay: Schema["CrisisReplay"]; demo?: string; recoveryTolerance: number | null;
}) {
  const reduceMotion = useReducedMotion();
  const { series, summary, target, shock_date: shockDate } = replay;
  const widthAxis = useMemo(() => lensAxis([0, ...series.flatMap((point) => [point.tracker_width_bp, point.split_width_bp])]), [series]);
  const last = series.length - 1;
  const shock = Math.max(0, series.findIndex((point) => point.date >= shockDate));
  const [frame, setFrame] = useState(demo === "recovery" ? last : demo === "crisis-race" ? shock : Math.max(0, shock - 1));
  const [playing, setPlaying] = useState(demo === "crisis-race" && !reduceMotion);
  const [speed, setSpeed] = useState<(typeof speeds)[number]>(1);
  const [seekCount, setSeekCount] = useState(0);
  const playbackFrame = useRef(frame);
  const displayedFrame = reduceMotion && !demo && seekCount === 0 ? last : Math.min(frame, last);
  const current = series[displayedFrame];
  const floor = recoveryTolerance === null ? null : target - recoveryTolerance;
  const tracker = floor === null ? null : coverageAfterShock(series, "tracker_coverage", floor, shock);
  const fixed = floor === null ? null : coverageAfterShock(series, "split_coverage", floor, shock);
  const toleranceShort = recoveryTolerance === null ? "" : percentagePoints(recoveryTolerance, "short");
  const trackerLow = series.findIndex(({ tracker_coverage }, index) => index >= shock && tracker_coverage === summary.tracker_min_coverage);
  const splitLow = series.findIndex(({ split_coverage }, index) => index >= shock && split_coverage === summary.split_min_coverage);
  const recoveryDay = tracker && tracker.recovery !== -1 && displayedFrame >= tracker.recovery ? series[tracker.recovery].date : null;
  const phase = displayedFrame < shock ? "before" : recoveryDay ? "recovery" : "shock";
  const promised = pct(target);
  const recoveryTitle = recoveryDay && `Drishti returned to within ${toleranceShort} of target on ${date(recoveryDay)}`;
  const recoveryNote = recoveryDay && floor !== null && current.tracker_coverage !== null && current.tracker_coverage < floor
    ? `Rolling coverage is now ${pct(current.tracker_coverage)}, below the ${pct(floor)} recovery threshold` : null;
  const title = recoveryTitle || (demo === "recovery" ? "How quickly coverage recovered after the shock"
    : phase === "before" ? "Before the shock, coverage tracks the target"
      : !fixed || fixed.dip === -1 ? "The shock hits: follow the rolling coverage" : "The shock hits: fixed-range coverage drops");
  const caption = phase === "before" ? "Coverage before the shock." : recoveryTitle
    ? `${recoveryTitle}.${recoveryNote ? " Rolling coverage is now below the recovery threshold." : ""}`
    : displayedFrame >= splitLow && splitLow !== -1
      ? `The fixed range falls to ${pct(summary.split_min_coverage)} coverage.`
      : "The IL&FS shock hits NBFC spreads.";

  const seek = useCallback((index: number) => {
    playbackFrame.current = index;
    setFrame(index);
    setSeekCount((count) => count + 1);
  }, []);
  const togglePlay = useCallback(() => {
    if (reduceMotion) return;
    if (!playing && playbackFrame.current >= last) seek(0);
    setPlaying(!playing);
  }, [last, playing, reduceMotion, seek]);

  useEffect(() => {
    if (!playing || reduceMotion) return;
    let animation = 0;
    let start: number | undefined;
    const from = playbackFrame.current;
    function advance(now: number) {
      start ??= now;
      const next = Math.min(last, from + Math.floor((now - start) * speed / frameMs));
      if (next !== playbackFrame.current) {
        playbackFrame.current = next;
        setFrame(next);
      }
      if (next < last) animation = requestAnimationFrame(advance);
      else setPlaying(false);
    }
    animation = requestAnimationFrame(advance);
    return () => cancelAnimationFrame(animation);
  }, [last, playing, reduceMotion, seekCount, speed]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.code !== "Space" || reduceMotion || document.querySelector("dialog[open]")) return;
      const target = event.target;
      if (target instanceof Element && target.closest("button,a,input,textarea,select,summary,[contenteditable]")) return;
      event.preventDefault();
      togglePlay();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [reduceMotion, togglePlay]);

  const reachedLow = displayedFrame === last ||
    (trackerLow !== -1 && splitLow !== -1 && displayedFrame >= Math.max(trackerLow, splitLow));
  const shockText = reachedLow
    ? rollingCoverageFloor(summary.tracker_min_coverage, summary.split_min_coverage)
    : "The IL&FS shock moves spreads. Adaptive and fixed ranges respond differently.";
  const recoveryText = displayedFrame === last && summary.recovery_trades_observed !== null
    ? `The tracker quantile took ${count(summary.recovery_trades_observed)} trades to reach the post-shock level.`
    : "Drishti updates its range as subsequent trades arrive.";

  return <>
    <header className="page-heading crisis-heading">
      <div><p className="eyebrow">Crisis replay · IL&FS default</p><h1>{title}</h1>
        {recoveryNote && <p className="caption">{recoveryNote}</p>}
      </div>
      <div className="replay-chip"><RotateCcw size={13} aria-hidden="true" /><strong>Replay mode</strong> · <code>{date(current.date)}</code> · not live</div>
    </header>
    <div className="crisis-grid" data-tour="crisis-race">
      <section className="panel crisis-chart">
        <div className="card-heading"><h2 className="eyebrow">Share of recent trades inside the range</h2>
          <span className="caption">Last {count(replay.window_trades)} trades, rolling · {promised} promised</span></div>
        <div className="crisis-race">
          <CoverageRace replay={replay} frame={displayedFrame} />
          <div className="range-width-heading" role="group" aria-labelledby="replay-width-title">
            <h2 className="eyebrow" id="replay-width-title">Range width</h2>
            <div className="range-width-values caption">
              <span className="series-title">Drishti <code>{bp(current.tracker_width_bp)}</code></span>
              <span className="series-title series-title--fixed">Fixed range <code>{bp(current.split_width_bp)}</code></span>
            </div>
          </div>
        </div>
      </section>
      <aside className="panel crisis-side" aria-label="Replay statistics">
        <div className="kpi"><h2 className="eyebrow series-title series-title--tracker">Drishti</h2>
          <div className="num-xl">{current.tracker_coverage === null ? "—" : pct(current.tracker_coverage)}</div>
          <p>{stayedWithinFloor(tracker, displayedFrame) ? `Stayed within ${toleranceShort} of target` : "Adaptive range"}</p>
          <RangeLens label="Drishti range width on a common basis-point scale" band={[0, current.tracker_width_bp]}
            unit="width" tone="tracker" axis={widthAxis} animate={!playing} /></div>
        <div className="kpi"><h2 className="eyebrow series-title series-title--fixed">Fixed range</h2>
          <div className="num-xl">{current.split_coverage === null ? "—" : pct(current.split_coverage)}</div>
          <p>Split conformal</p>
          <RangeLens label="Fixed range width on a common basis-point scale" band={[0, current.split_width_bp]}
            unit="width" tone="fixed" axis={widthAxis} animate={!playing} /></div>
        <section className="back-to" data-tour="recovery">
          <div role="group" aria-labelledby="replay-quantile-title">
            <h2 className="eyebrow" id="replay-quantile-title">Tracker quantile adaptation</h2>
            <p>To post-shock level <span>{summary.recovery_trades_observed === null ? "No adaptation recorded"
              : recoveredTrades(summary.recovery_trades_observed, tracker, displayedFrame, last, toleranceShort)}</span></p>
            <p>Predicted <span>≈ {decimal(summary.recovery_trades_predicted)} trades</span></p>
          </div>
          <div>
            <h2 className="eyebrow">{floor === null ? "Recovery after the shock" : `Within ${toleranceShort} of ${promised} after`}</h2>
            <p>Fixed range <span>{recoveredTrades(summary.recovery_trades_split_observed, fixed, displayedFrame, last, toleranceShort)}</span></p>
          </div>
        </section>
        <div className="caption-cards" aria-label="Replay phases">
          <div className={phase === "before" ? "current" : undefined} aria-current={phase === "before" ? "step" : undefined}>
            <strong>Before</strong><p>Measured coverage leading up to the shock</p>
          </div>
          <div className={phase === "shock" ? "current" : undefined} aria-current={phase === "shock" ? "step" : undefined}>
            <strong>The shock</strong><p>{shockText}</p>
          </div>
          <div className={phase === "recovery" ? "current" : undefined} aria-current={phase === "recovery" ? "step" : undefined}>
            <strong>Recovery</strong><p>{recoveryText}</p>
          </div>
        </div>
      </aside>
    </div>
    <p className="sr-only" role="status">{caption}</p>
    <div className="replay-controls-bar" aria-label="Replay controls">
      {!reduceMotion && <>
        <Button aria-label={playing ? "Pause" : "Play"} onClick={togglePlay}>
          {playing ? <Pause size={15} aria-hidden="true" /> : <Play size={15} aria-hidden="true" />}
        </Button>
        <div className="replay-speeds" role="group" aria-label="Playback speed">
          {speeds.map((multiple) => <button key={multiple} type="button" aria-pressed={speed === multiple}
            className={speed === multiple ? "selected" : undefined} onClick={() => setSpeed(multiple)}>{count(multiple)}×</button>)}
        </div>
      </>}
      <input aria-label="Replay position" aria-valuetext={date(current.date)} type="range" min={0} max={last}
        list="crisis-shock-tick" value={displayedFrame} onChange={(event) => { setPlaying(false); seek(Number(event.target.value)); }} />
      <datalist id="crisis-shock-tick"><option value={shock} label="Shock" /></datalist>
      <code>{date(current.date)}</code>
      {!reduceMotion && <Button className="jump-to-shock" onClick={() => {
        seek(shock);
        setPlaying(true);
      }}>Jump to shock</Button>}
    </div>
  </>;
}

export function Crisis({ demo }: { demo?: string }) {
  const replay = useFixture<"CrisisReplay">("/crisis/replay", false);
  const recoveryTolerance = useCrisisRecoveryTolerance();
  if (isMissingCrisisReplay(replay.error)) return <>
    <header className="page-heading"><h1>Crisis Replay</h1></header>
    <EmptyState {...noShock} />
  </>;
  if (replay.data && !replay.error) {
    if (!replay.data.series.length) return <>
      <header className="page-heading"><h1>Crisis Replay</h1></header>
      <EmptyState title="No replay data" body="There are no rolling coverage observations for this event."
        action={<a href="/calibration" className="button button--primary">Open Calibration Lab</a>} />
    </>;
    return <CrisisReplay key={`${replay.data.meta.config_hash}:${demo ?? ""}`} replay={replay.data} demo={demo} recoveryTolerance={recoveryTolerance} />;
  }
  return <>
    <header className="page-heading"><h1>Crisis Replay</h1></header>
    <div className="crisis-grid panel-state-grid">
      {["Share of recent trades inside the range", "Back to target after"].map((title) => <section key={title} className="panel crisis-chart">
        <FixturePanel title={title} pending={replay.isPending} error={replay.error} retry={() => void replay.refetch()} large />
      </section>)}
    </div>
    {replay.isPending && <div className="caption-cards">
      {["Before", "The shock", "Recovery"].map((phase) => <div key={phase}><strong>{phase}</strong></div>)}
    </div>}
  </>;
}
