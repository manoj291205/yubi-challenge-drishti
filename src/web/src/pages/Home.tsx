import { useState } from "react";
import { ArrowRight, Play } from "lucide-react";
import { useFixture } from "../api/hooks";
import { Button } from "../components/Button";
import { Chart, Heatmap } from "../components/Charts";
import { FixturePanel } from "../components/FixturePanel";
import { EmptyState, TierBadge } from "../components/Valuation";
import { bp, date, pct } from "../lib/format";
import { chartColors } from "../theme/echarts";

const method = [
  ["Last trade", "Start from the bond’s own last eligible trade."],
  ["Market move", "Add how similar bonds moved since then."],
  ["Model", "Adjust for sector, rating cell and staleness."],
  ["Proven range", "Check the interval against subsequent trades."],
] as const;

export function Home({ asOf, startTour, navigate }: { asOf: string; startTour: () => void; navigate: (path: string) => void }) {
  const market = useFixture<"MarketOverview">(`/market/overview?date=${asOf}`);
  const calibration = useFixture<"CalibrationSummary">("/calibration/summary");
  const crisis = useFixture<"CrisisReplay">("/crisis/replay");
  const [selection, setSelection] = useState<{ sector: string; rating: string } | null>(null);
  const listing = useFixture<"BondList">(selection ? `/bonds?${new URLSearchParams(selection)}` : null, false);
  const overview = market.data;
  const summary = calibration.data;
  const replay = crisis.data?.summary;
  const widest = overview?.spread_heatmap.reduce<NonNullable<typeof overview>["spread_heatmap"][number] | undefined>(
    (current, cell) => current === undefined || cell.spread_bp > current.spread_bp ? cell : current, undefined);
  const dmTests = summary?.tests.filter((test) => /^dm_vs_b[012]$/i.test(test.name)) ?? [];
  const sample = overview?.top_movers.find((mover) => mover.isin === "INE9Q1A07NN2")?.isin ?? "INE9Q1A07NN2";

  return <div className="page-grid home-grid">
    <div className="home-left">
      <section className="hero">
        <p className="eyebrow">Fair value for bonds that rarely trade</p><span className="sample-tag">Sample data</span>
        <h1>A fair price for every bond, and a range you can check.</h1>
        <p className="lead">Most Indian corporate bonds rarely trade. Drishti estimates a fair price and checks its range against subsequent trades.</p>
        <div className="hero-actions">
          <Button variant="primary" onClick={startTour}><Play size={15} /> Start the tour</Button>
          <button className="tertiary" onClick={() => navigate(`/bond/${sample}`)}>Open a sample bond <ArrowRight size={15} /></button>
        </div>
      </section>
      <section>
        <h2 className="eyebrow">Confidence metrics, proven by backtest</h2>
        <div className="proof-strip">
          <article className="proof"><FixturePanel title="Coverage" pending={calibration.isPending} error={calibration.error} retry={() => void calibration.refetch()}>
            {summary && <><strong className="num-xl">{pct(summary.overall.coverage)}</strong><p>Inside the promised {pct(1 - summary.alpha)} interval. CI {pct(summary.overall.ci_low)}–{pct(summary.overall.ci_high)}.</p><a href="/calibration">How we know <ArrowRight size={13} /></a></>}
          </FixturePanel></article>
          <article className="proof"><FixturePanel title="Baseline comparison" pending={calibration.isPending} error={calibration.error} retry={() => void calibration.refetch()}>
            {summary && <><strong className="num-xl">{dmTests.filter((test) => test.reject_at_5pct && test.statistic < 0).length} of {dmTests.length}</strong><p>Baselines beaten in the Diebold–Mariano tests.</p><a href="/calibration">How we know <ArrowRight size={13} /></a></>}
          </FixturePanel></article>
          <article className="proof"><FixturePanel title="Crisis recovery" pending={crisis.isPending} error={crisis.error} retry={() => void crisis.refetch()}>
            {replay && <><strong className="num-xl">{replay.recovery_trades_observed === null ? "—" : `${replay.recovery_trades_observed} trades`}</strong><p>{replay.recovery_trades_observed === null ? "No recovery count recorded." : `Observed after the shock. Predicted: ${replay.recovery_trades_predicted ?? "—"} trades.`}</p><a href="/crisis">Watch the replay <ArrowRight size={13} /></a></>}
          </FixturePanel></article>
        </div>
      </section>
      <section><h2 className="eyebrow">How it works</h2><ol className="steps">
        {method.map(([title, copy], index) => <li key={title} className={index === method.length - 1 ? "step active" : "step"}><span>{index + 1}</span><strong>{title}</strong><p>{copy}</p></li>)}
      </ol></section>
    </div>
    <section className="panel market-card">
      <FixturePanel title="Market today" pending={market.isPending} error={market.error} retry={() => void market.refetch()}>
        {overview && (widest ? <><header className="card-heading"><h2>{widest.sector} · {widest.rating_bucket} spreads are the widest.</h2><code>{date(overview.meta.as_of)}</code></header>
          <Heatmap cells={overview.spread_heatmap.map((cell) => ({ sector: cell.sector, rating: cell.rating_bucket, spread: cell.spread_bp, change: cell.change_bp }))} onCell={(sector, rating) => setSelection({ sector, rating })} />
          <p className="caption">Spread over G-sec, bp. Select a cell to list its bonds.</p>
          {selection && <div className="market-bonds">
            <Button onClick={() => setSelection(null)}>Close bond list</Button>
            <FixturePanel title={`${selection.sector} · ${selection.rating}`} pending={listing.isPending} error={listing.error} retry={() => void listing.refetch()}>
              {listing.data?.items.length ? <ul>{listing.data.items.map((bond) => <li key={bond.isin}><a href={`/bond/${bond.isin}`} onClick={(event) => { event.preventDefault(); navigate(`/bond/${bond.isin}`); }}><code>{bond.isin}</code> {bond.issuer} · {bond.rating} <TierBadge tier={bond.tier} size="sm" /></a></li>)}</ul> : <p>No sample bonds in this group.</p>}
            </FixturePanel>
          </div>}
          <div className="hairline" /><h2 className="eyebrow">G-sec curve</h2>
          <Chart label="G-sec curve today and previous observation" option={{
            grid: { left: 6, right: 42, top: 30, bottom: 22 }, legend: { top: 0 },
            xAxis: { type: "value", axisLabel: { formatter: "{value}y" }, splitLine: { show: false } },
            yAxis: { type: "value", position: "right", scale: true, axisLabel: { formatter: "{value}%" } },
            series: [{ name: "Today", type: "line", showSymbol: false, data: overview.curve.points.map(({ tenor_years, zero_pct }) => [tenor_years, zero_pct]) },
              { name: "20 days ago", type: "line", showSymbol: false, lineStyle: { type: "dashed", color: chartColors.muted }, data: overview.curve_prev.points.map(({ tenor_years, zero_pct }) => [tenor_years, zero_pct]) }],
          }} />
          <p className="caption">Curve fit RMSE · {bp(overview.curve.rmse_bp)}</p>
          <div className="hairline" /><p className="traded"><span className="eyebrow">Traded today</span><strong>{overview.traded_today.toLocaleString("en-IN")}</strong> of {overview.universe_size.toLocaleString("en-IN")} bonds</p>
        </> : <EmptyState title="No spreads for this date" body="There are no comparable spreads in this market snapshot." action={<Button onClick={() => navigate(`/bond/${sample}`)}>Open a sample bond</Button>} />)}
      </FixturePanel>
    </section>
  </div>;
}
