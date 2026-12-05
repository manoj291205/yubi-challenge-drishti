import { useState } from "react";
import { ArrowRight, Play } from "lucide-react";
import { useBondCatalog, useFixture } from "../api/hooks";
import { mode } from "../api/client";
import { Button } from "../components/Button";
import { CurveMini, Heatmap } from "../components/Charts";
import { FixturePanel } from "../components/FixturePanel";
import { EmptyState, TierBadge } from "../components/Valuation";
import { bp, count, date, decimal, pValue, pct, rollingCoverageFloor } from "../lib/format";
import { useAppState } from "../state/store";
import { isMissingCrisisReplay, noShock } from "./crisisReplayState";

const method = [
  ["Last trade", "Start from the bond’s own last eligible trade."],
  ["Market move", "Add how similar bonds moved since then."],
  ["Model", "Adjust for sector, rating cell and staleness."],
  ["Proven range", "Check the interval against subsequent trades."],
] as const;

const ratingBuckets: Record<string, readonly string[]> = {
  AAA: ["AAA"],
  AA: ["AA+", "AA", "AA-"],
  A: ["A+", "A", "A-"],
  "BBB and below": ["BBB+", "BBB", "BBB-", "BB", "B", "C", "D"],
};

export function Home({ asOf, startTour, navigate }: { asOf: string; startTour: () => void; navigate: (path: string) => void }) {
  const { alpha } = useAppState();
  const market = useFixture<"MarketOverview">(asOf ? `/market/overview?date=${asOf}` : null);
  const calibration = useFixture<"CalibrationSummary">(alpha === null || mode() === "live" ? "/calibration/summary" : `/calibration/summary?alpha=${alpha}`);
  const crisis = useFixture<"CrisisReplay">("/crisis/replay");
  const [selection, setSelection] = useState<{ sector: string; rating: string } | null>(null);
  const listing = useBondCatalog(selection?.sector ?? null);
  const bucket = selection?.rating === "BBB+ and below" ? "BBB and below" : selection?.rating;
  const cellBonds = listing.data?.items.filter(({ rating }) => bucket && (ratingBuckets[bucket] ?? [bucket]).includes(rating));
  const overview = market.data;
  const summary = calibration.data;
  const replay = crisis.data?.summary;
  const missingReplay = isMissingCrisisReplay(crisis.error);
  const widest = overview?.spread_heatmap.reduce<NonNullable<typeof overview>["spread_heatmap"][number] | undefined>(
    (current, cell) => current === undefined || cell.spread_bp > current.spread_bp ? cell : current, undefined);
  const dmTests = summary?.tests.filter((test) => /^dm_vs_b[012]$/i.test(test.name)) ?? [];
  const baselinesBeaten = dmTests.filter((test) => test.reject_at_5pct && test.statistic < 0);
  const amfiTest = baselinesBeaten.find((test) => test.name.toLowerCase() === "dm_vs_b2");
  const sample = overview?.top_movers[0]?.isin;

  return <div className="page-grid home-grid">
    <section className="hero">
      <p className="eyebrow">Fair value for bonds that rarely trade</p>{mode() === "fixtures" && <span className="sample-tag">Sample data</span>}
      <h1>A fair price for every bond, and a range you can check.</h1>
      <p className="lead">Most Indian corporate bonds rarely trade. Drishti estimates a fair price and checks its range against subsequent trades.</p>
      <p className="caption">Synthetic data calibrated to published Indian market numbers.</p>
      <div className="hero-actions">
        <Button variant="primary" onClick={startTour}><Play size={15} /> Start the tour</Button>
        {sample && <button className="tertiary" onClick={() => navigate(`/bond/${sample}`)}>
          {mode() === "fixtures" ? "Open a sample bond" : "Open a bond"} <ArrowRight size={15} />
        </button>}
      </div>
    </section>
    <section>
      <h2 className="eyebrow proof-heading">Confidence metrics, proven by backtest</h2>
      <div className="proof-strip">
        <article className="proof"><FixturePanel title="Coverage" pending={calibration.isPending} error={calibration.error} retry={() => void calibration.refetch()}>
          {summary && <><strong className="num-xl">{pct(summary.overall.coverage)}</strong><p>of {count(summary.overall.n)} test trades landed inside the promised {pct(1 - summary.alpha)} interval.</p><a href="/calibration">How we know <ArrowRight size={13} /></a></>}
        </FixturePanel></article>
        <article className="proof"><FixturePanel title="Baseline comparison" pending={calibration.isPending} error={calibration.error} retry={() => void calibration.refetch()}>
          {summary && <><strong className="num-xl">{count(baselinesBeaten.length)} of {count(dmTests.length)}</strong><p>Baselines beaten in the Diebold–Mariano tests{amfiTest ? `, including AMFI (${pValue(amfiTest.p_value)}).` : "."}</p><a href="/calibration">How we know <ArrowRight size={13} /></a></>}
        </FixturePanel></article>
        <article className="proof proof--crisis"><FixturePanel title="Crisis recovery" pending={crisis.isPending} error={missingReplay ? null : crisis.error} retry={() => void crisis.refetch()}>
          {missingReplay ? <p><strong>{noShock.title}</strong> {noShock.body}</p> : replay && <>
            <strong className="num-xl">{replay.recovery_trades_observed === null ? "No adaptation recorded" : `${count(replay.recovery_trades_observed)} trades`}</strong>
            {replay.recovery_trades_observed !== null && <p>Trades for the tracker quantile to reach the post-shock level.</p>}
            <p>Predicted: {decimal(replay.recovery_trades_predicted)} trades.</p>
            <p>{rollingCoverageFloor(replay.tracker_min_coverage, replay.split_min_coverage)}</p>
            <a href="/crisis">Watch the replay <ArrowRight size={13} /></a>
          </>}
        </FixturePanel></article>
      </div>
    </section>
    <section><h2 className="eyebrow">How it works</h2><ol className="steps">
      {method.map(([title, copy], index) => <li key={title} className={index === method.length - 1 ? "step active" : "step"}><span>{index + 1}</span><strong>{title}</strong><p>{copy}</p></li>)}
    </ol></section>
    <section className="panel market-card">
      <FixturePanel title="Market today" pending={market.isPending} error={market.error} retry={() => void market.refetch()} large>
        {overview && (widest ? <><header className="card-heading"><h2>{widest.sector} · {widest.rating_bucket} spreads are the widest.</h2><code>{date(overview.meta.as_of)}</code></header>
          <Heatmap cells={overview.spread_heatmap.map((cell) => ({ sector: cell.sector, rating: cell.rating_bucket, spread: cell.spread_bp, change: cell.change_bp }))} onCell={(sector, rating) => setSelection({ sector, rating })} />
          <p className="caption">Spread over G-sec, bp. Select a cell to list its bonds.</p>
          {selection && <div className="market-bonds">
            <Button onClick={() => setSelection(null)}>Close bond list</Button>
            <FixturePanel title={`${selection.sector} · ${selection.rating}`} pending={listing.isPending} error={listing.error} retry={() => void listing.refetch()}>
              {cellBonds?.length ? <ul>{cellBonds.map((bond) => <li key={bond.isin}><a href={`/bond/${bond.isin}`} onClick={(event) => { event.preventDefault(); navigate(`/bond/${bond.isin}`); }}><code>{bond.isin}</code> {bond.issuer} · {bond.rating} <TierBadge tier={bond.tier} size="sm" /></a></li>)}</ul> : <p>No bonds in this group.</p>}
            </FixturePanel>
          </div>}
          <div className="hairline" /><h2 className="eyebrow">G-sec curve</h2>
          <CurveMini curve={overview.curve} curve_prev={overview.curve_prev} />
          <p className="caption">Curve fit RMSE · {bp(overview.curve.rmse_bp)}</p>
          <div className="hairline" /><p className="traded"><span className="eyebrow">Traded today</span><strong>{count(overview.traded_today)}</strong> of {count(overview.universe_size)} bonds</p>
        </> : <EmptyState title="No spreads for this date" body="There are no comparable spreads in this market snapshot." action={<Button onClick={() => navigate(sample ? `/bond/${sample}` : "/bond")}>{sample ? "Open a sample bond" : "Find a bond"}</Button>} />)}
      </FixturePanel>
    </section>
  </div>;
}
