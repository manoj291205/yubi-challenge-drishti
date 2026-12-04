import { useState } from "react";
import { mode } from "../api/client";
import { useConfigPreview, useFixture, type Schema } from "../api/hooks";
import { Button } from "../components/Button";
import { baselineNames, CoverageTable, modelWins, TestCard } from "../components/CalibrationKit";
import { ReliabilityChart } from "../components/Charts";
import { FixturePanel } from "../components/FixturePanel";
import { EmptyState, ErrorPanel } from "../components/Valuation";
import { autoShare, bp, count, date, decimal, pct } from "../lib/format";
import { useAppState } from "../state/store";

const coverageAlphas = [0.2, 0.1, 0.05] as const;

function AlphaPreview({ currentAlpha, alphas, openConfig }: {
  currentAlpha: number; alphas: readonly number[]; openConfig: (alpha: number) => void;
}) {
  const [index, setIndex] = useState(() => Math.max(alphas.indexOf(currentAlpha), 0));
  const preview = useConfigPreview();
  const alpha = alphas[index] ?? alphas[0];
  const request = { changes: { "conformal.alpha": alpha } };
  const result = preview.data;
  return <div className="alpha-preview">
    <div className="slider-copy"><label className="eyebrow" htmlFor="alpha-preview">Try a stricter promise</label><span>Preview only</span></div>
    <p className="caption">Live {pct(1 - currentAlpha)}</p>
    <input id="alpha-preview" type="range" min={0} max={alphas.length - 1} step={1} value={Math.min(index, alphas.length - 1)}
      aria-valuetext={pct(1 - alpha)} onChange={(event) => {
        const selected = Number(event.target.value);
        setIndex(selected);
        preview.mutate({ changes: { "conformal.alpha": alphas[selected] } });
      }} />
    <div className="slider-marks">{alphas.map((step) => <code key={step}>{pct(1 - step)}</code>)}</div>
    {preview.isPending && <p role="status">Loading preview</p>}
    {preview.error && <ErrorPanel code={"code" in preview.error ? String(preview.error.code) : "preview_failed"}
      message={preview.error.message} onRetry={() => preview.mutate(request)} />}
    {result && <>
      <div className="preview-values">
        <div>Inside <strong>{pct(result.coverage_after)}</strong><small>was {pct(result.coverage_before)}</small></div>
        <div>Width <strong>{bp(result.width_bp_after)}</strong><small>was {bp(result.width_bp_before)}</small></div>
        <div>Auto <strong>{autoShare(result.tier_counts_after)}</strong><small>was {autoShare(result.tier_counts_before)}</small></div>
      </div>
      <Button onClick={() => openConfig(alpha)}>Apply in Live config</Button>
    </>}
  </div>;
}

function Metric({ title, value, detail }: { title: string; value: string; detail: string }) {
  return <div className="kpi"><h2 className="eyebrow">{title}</h2><div className="num-xl">{value}</div><p>{detail}</p></div>;
}

function CalibrationResults({ summary, alphas, openConfig }: {
  summary: Schema["CalibrationSummary"]; alphas: readonly number[]; openConfig: (alpha: number) => void;
}) {
  const [group, setGroup] = useState<"cells" | "unions">("cells");
  const { overall, scores, reliability, tests, alpha } = summary;
  const model = scores.find(({ method }) => method === "model");
  const dmTests = tests.filter(({ name }) => /^dm_vs_/i.test(name));
  const missedGroups = summary[group].filter(({ within_target }) => !within_target).length;
  return <>
    <div className="page-heading">
      <div>
        <p className="eyebrow">Calibration Lab · confidence metrics</p>
        <h1>We promised {pct(1 - alpha)}. Real trades landed inside {pct(overall.coverage)} of the time.</h1>
        <p>Tested on {count(overall.n)} trades · snapshot as of {date(summary.meta.as_of)}.</p>
      </div>
      {mode() === "fixtures" && <span className="sample-tag">Sample data</span>}
    </div>
    <section className="kpi-strip" aria-label="Calibration results" data-tour="calibration-kpis">
      <Metric title="Trades inside the range" value={pct(overall.coverage)}
        detail={`Promised ${pct(1 - alpha)} · 95% CI ${pct(overall.ci_low)} – ${pct(overall.ci_high)}`} />
      <Metric title="Typical range width" value={bp(overall.mean_width_bp)}
        detail={model?.interval_score == null ? "Interval score unavailable" : `Interval score ${decimal(model.interval_score)} bp`} />
      <Metric title="Point error (MAE)" value={model ? `${decimal(model.mae_bp, 1, 1)} bp` : "—"}
        detail={scores.filter(({ method }) => method === "B2" || method === "B0").map(({ method, mae_bp }) =>
          `${baselineNames[method as "B2" | "B0"]} ${decimal(mae_bp, 1, 1)} bp`).join(" · ")} />
      <Metric title="Beats today’s methods" value={`${count(dmTests.filter(modelWins).length)} of ${count(dmTests.length)}`}
        detail="Diebold–Mariano baseline comparisons" />
    </section>
    <div className="cal-grid">
      <section className="panel" data-tour="reliability">
        <p className="eyebrow">Promised vs actual</p>
        <h2>Promises checked against trades.</h2>
        <ReliabilityChart points={reliability.map(({ nominal, empirical, ci_low, ci_high }) =>
          ({ nominal, empirical, low: ci_low, high: ci_high }))} />
        <p className="caption">The diagonal is the promised rate. Bars show the 95% Clopper–Pearson interval.</p>
        <AlphaPreview key={alphas.join(",")} currentAlpha={alpha} alphas={alphas} openConfig={openConfig} />
      </section>
      <section className="panel coverage-panel">
        <div className="card-heading">
          <p className="eyebrow">By bond group</p>
          <span className="caption">{count(missedGroups)} of {count(summary[group].length)} groups need attention</span>
        </div>
        <div className="coverage-mode" role="group" aria-label="Group type">
          <Button aria-pressed={group === "cells"} onClick={() => setGroup("cells")}>Cells</Button>
          <Button aria-pressed={group === "unions"} onClick={() => setGroup("unions")}>Unions</Button>
        </div>
        <CoverageTable key={group} cells={summary[group]} />
      </section>
      <section className="panel">
        <p className="eyebrow">How we know</p>
        {tests.length ? tests.filter(({ name }) => name !== "christoffersen_cc")
          .map((test) => <TestCard key={test.name} test={test} scores={scores} />) : <p>No tests were recorded.</p>}
        <details className="score-details">
          <summary>Additional test and model scores</summary>
          {tests.filter(({ name }) => name === "christoffersen_cc")
            .map((test) => <TestCard key={test.name} test={test} scores={scores} />)}
          <table className="data-table">
            <caption className="sr-only">Scores in basis points</caption>
            <thead><tr><th scope="col">Method</th><th scope="col">MAE</th><th scope="col">RMSE</th><th scope="col">Interval</th></tr></thead>
            <tbody>{scores.map((score) => <tr key={score.method}>
              <th scope="row">{score.method}</th><td><code>{decimal(score.mae_bp, 1, 1)}</code></td>
              <td><code>{decimal(score.rmse_bp, 1, 1)}</code></td>
              <td><code>{score.interval_score == null ? "—" : decimal(score.interval_score)}</code></td>
            </tr>)}</tbody>
          </table>
        </details>
      </section>
    </div>
  </>;
}

export function Calibration({ openConfig }: { openConfig: (alpha: number) => void }) {
  const { alpha } = useAppState();
  const config = useFixture<"ConfigView">("/config");
  const configured = config.data?.fields.find(({ key }) => key === "eval.alphas")?.value;
  const alphas = Array.isArray(configured) && configured.length > 0 &&
    configured.every((alpha): alpha is number => typeof alpha === "number" && alpha > 0 && alpha < 0.5)
    ? configured : coverageAlphas;
  const summary = useFixture<"CalibrationSummary">(alpha === null || mode() === "live" ? "/calibration/summary" : `/calibration/summary?alpha=${alpha}`);
  const fallback = ["Promised vs actual", "By bond group", "How we know"];
  return <section aria-label="Calibration Lab">
    {summary.data && !summary.error
      ? summary.data.overall.n > 0 ? <CalibrationResults summary={summary.data} alphas={alphas} openConfig={openConfig} />
        : <>
          <header className="page-heading"><h1>Calibration Lab</h1></header>
          <EmptyState title="No calibration results" body="No trades were available for this backtest."
            action={<a href="/" className="button button--primary">Return home</a>} />
        </>
      : <>
        <header className="page-heading"><h1>Calibration Lab</h1></header>
        <div className="cal-grid panel-state-grid">{fallback.map((title) => <section key={title} className="panel">
          <FixturePanel title={title} pending={summary.isPending} error={summary.error} retry={() => void summary.refetch()} large />
        </section>)}</div>
      </>}
  </section>;
}
