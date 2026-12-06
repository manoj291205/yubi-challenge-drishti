import { Upload, TriangleAlert, CircleX } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { type Schema, useBatchConfig, useBatchSample, useBatchValuation, useBondCatalog } from "../api/hooks";
import { mode } from "../api/client";
import { Button } from "../components/Button";
import { FixturePanel } from "../components/FixturePanel";
import { lensAxis, RangeLens } from "../components/RangeLens";
import { Toast } from "../components/Toast";
import { ErrorPanel, TierBadge } from "../components/Valuation";
import { exportPortfolioCsv, holdingsCsv, parseBatch } from "../lib/batch";
import { count, intervalLabel, rupees, seconds } from "../lib/format";
import { useAppState } from "../state/store";

function Money({ value, unit = "full" }: { value: string; unit?: "full" | "crore" }) {
  return <><span className="rupee">₹</span>{rupees(value, unit).slice(1)}</>;
}

function BatchResults({ portfolio, alpha, stale, revalue, reset }: {
  portfolio: Schema["BatchResponse"]; alpha: number | null; stale: boolean; revalue: () => void; reset: () => void;
}) {
  const identifiers = portfolio.rows.filter(({ status }) => status !== "unknown_isin").map(({ isin }) => isin);
  const listing = useBondCatalog(undefined, identifiers);
  const [notice, setNotice] = useState("");
  const bonds = listing.data?.items ?? [];
  const rows = portfolio.rows.filter(({ status }) => status === "ok");
  const holdingAxis = useMemo(() => lensAxis(portfolio.rows.flatMap(({ status, value_inr, value_band_inr }) =>
    status !== "ok" || value_inr === null ? [] : [value_inr, ...(value_band_inr ?? [])])), [portfolio.rows]);
  const excluded = portfolio.rows.filter(({ status }) => status !== "ok");
  const review = rows.filter(({ tier }) => tier === "review").length;
  const challenge = rows.filter(({ tier }) => tier === "challenge").length;
  const { nav } = portfolio;
  function download() {
    const url = URL.createObjectURL(new Blob([exportPortfolioCsv(portfolio, bonds)], { type: "text/csv;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = `drishti-batch-${portfolio.meta.as_of}.csv`;
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    setNotice("CSV exported.");
  }
  return <>
    <header className="page-heading">
      <div><p className="eyebrow">Batch valuation</p>
        <h1>{stale ? `Previous portfolio value was ${rupees(nav.value_inr, "crore")}` : `Your portfolio is worth ${rupees(nav.value_inr, "crore")} today`}</h1>
        <p>{count(portfolio.rows.length)} bonds sent · {count(nav.n_valued)} valued · {count(nav.n_excluded)} left out</p>
        {stale && <p role="status">This batch result is stale. Revalue these holdings using the current configuration.</p>}
      </div>
      <div className="batch-actions">
        {stale && <Button variant="primary" onClick={revalue}>Revalue holdings</Button>}
        <Button disabled={listing.isFetching} onClick={download}>Export CSV</Button>
        <Button variant="quiet" onClick={reset}>New batch</Button>
        {mode() === "fixtures" && <span className="sample-tag">Sample data</span>}
      </div>
    </header>
    <section className="kpi-strip batch-kpis" aria-label="Portfolio totals" data-tour="batch-kpis">
      <div className="kpi"><h2 className="eyebrow">Portfolio value</h2><div className="num-xl"><Money value={nav.value_inr} unit="crore" /></div><p>Sum of valued holdings</p></div>
      <div className="kpi"><h2 className="eyebrow">Range if every bond hit its edge</h2>
        <RangeLens label="Portfolio value range" band={nav.range_inr} point={nav.value_inr} unit="inr-crore" />
        <p>Range if every bond sat at its band edge. No coverage promise.</p></div>
      <div className="kpi"><h2 className="eyebrow">Needs a person</h2><div className="num-xl">{count(review + challenge)} of {count(nav.n_valued)}</div><p>{count(review)} to review · {count(challenge)} to challenge</p></div>
      <div className="kpi"><h2 className="eyebrow">Speed</h2><div className="num-xl">{seconds(portfolio.elapsed_ms / 1000)}</div><p>Server time for the whole portfolio</p></div>
    </section>
    <div className={excluded.length ? "batch-result-grid" : "batch-result-grid batch-result-grid--all-valued"}>
      <section className="panel table-panel">
        {listing.error && <ErrorPanel code="bonds_unavailable" message={listing.error.message} onRetry={() => void listing.refetch()} />}
        <div className="table-scroll" tabIndex={0} role="region" aria-label="Valued holdings table">
          <table className="data-table batch-table">
            <caption className="sr-only">Valued holdings</caption>
            <thead><tr><th scope="col">Bond</th><th scope="col">Rating</th><th scope="col">Face</th><th scope="col">Value</th>
              <th scope="col">{stale ? "Previous value range" : alpha === null ? "Value range" : intervalLabel(1 - alpha)}</th><th scope="col">Tier</th></tr></thead>
            <tbody>{rows.map((row, index) => {
              const bond = bonds.find(({ isin }) => isin === row.isin);
              return <tr key={`${index}:${row.isin}`}>
                <th scope="row">{bond ? <>{bond.issuer} <code className="batch-isin">{row.isin}</code></> : <code>{row.isin}</code>}</th>
                <td>{bond?.rating ?? "—"} {row.priced_like_flag && <span className="warning-icon" title="Priced like a lower grade"><TriangleAlert size={14} aria-hidden="true" /><span className="sr-only">Priced like a lower grade</span></span>}</td>
                <td><code><Money value={row.face_inr} /></code></td>
                <td><code>{row.value_inr === null ? "—" : <Money value={row.value_inr} />}</code></td>
                <td><RangeLens label={`Holding value range for ${row.isin}`} band={row.value_band_inr} point={row.value_inr ?? undefined}
                  unit="inr" size="inline" tone={row.tier ?? undefined} axis={holdingAxis} /></td>
                <td>{row.tier ? <TierBadge tier={row.tier} size="sm" /> : "—"}</td>
              </tr>;
            })}</tbody>
          </table>
        </div>
        {rows.length === 0 && <p className="table-footer">There are no valued holdings in this batch.</p>}
        <p className="table-footer caption"><span>{count(rows.length)} valued{excluded.length === 0 && " · every submitted holding was valued"}</span><span><TriangleAlert size={13} aria-hidden="true" /> Market prices this bond below its rating</span></p>
      </section>
      {excluded.length > 0 && <aside className="panel left-out" aria-label="Left out holdings">
        <h2 className="eyebrow">Left out ({count(excluded.length)})</h2>
        <p>These holdings were left out of the portfolio value</p>
        {excluded.map(({ isin, status }, index) => <div key={`${index}:${isin}`}>
          <span><CircleX size={13} aria-hidden="true" /> <code>{isin}</code></span>
          <strong>{status === "unknown_isin" ? "Unknown ISIN" : "Excluded: not enough data"}</strong>
          <span>{status === "unknown_isin" ? "Check the ISIN or add it to the bond universe." : "Too few comparable trades to price safely."}</span>
        </div>)}
      </aside>}
    </div>
    {notice && <Toast message={notice} dismiss={() => setNotice("")} />}
  </>;
}

export function Batch({ asOf, demo = false }: { asOf: string; demo?: boolean }) {
  const { alpha, meta } = useAppState();
  const [input, setInput] = useState("");
  const [onlyErrors, setOnlyErrors] = useState(false);
  const [fileError, setFileError] = useState("");
  const fileInput = useRef<HTMLInputElement>(null);
  const sample = useBatchSample();
  const valuation = useBatchValuation();
  const config = useBatchConfig(Boolean(valuation.data));
  const currentHash = config.data?.meta.config_hash ?? meta.config_hash;
  const demoStarted = useRef(false);
  const loadSampleHoldings = sample.mutate;
  const submitValuation = valuation.mutate;
  useEffect(() => {
    if (!demo || !asOf || demoStarted.current) return;
    demoStarted.current = true;
    loadSampleHoldings(undefined, { onSuccess: ({ holdings }) => {
      setInput(holdingsCsv(holdings));
      submitValuation({ holdings, date: asOf, alpha });
    } });
  }, [alpha, asOf, demo, loadSampleHoldings, submitValuation]);
  const { holdings, errors } = parseBatch(input);
  const rows = holdings.length + errors.length;
  const disabled = holdings.length === 0 || !asOf || sample.isPending || valuation.isPending;
  const request = { holdings, date: asOf, alpha };
  function loadSample() {
    sample.mutate(undefined, { onSuccess: ({ holdings: sampleHoldings }) => {
      setInput(holdingsCsv(sampleHoldings));
      setOnlyErrors(false);
      valuation.reset();
    } });
  }
  async function readFile(file: File | undefined) {
    if (!file) return;
    setFileError("");
    if (!file.name.toLowerCase().endsWith(".csv")) {
      setFileError("Choose a .csv file with ISIN and face value columns.");
      return;
    }
    try {
      setInput(await file.text());
      setOnlyErrors(false);
      valuation.reset();
    } catch {
      setFileError("Could not read the CSV file. Choose the file again.");
    }
  }
  if (valuation.data) return <BatchResults portfolio={valuation.data} alpha={valuation.variables?.alpha ?? alpha}
    stale={valuation.data.meta.config_hash !== currentHash}
    revalue={() => valuation.mutate(request)} reset={() => {
      setInput(""); setOnlyErrors(false); valuation.reset();
    }} />;
  return <>
    <header className="page-heading">
      <div><p className="eyebrow">Batch valuation</p>
        <h1>{errors.length ? `${count(errors.length)} ${errors.length === 1 ? "row needs" : "rows need"} a quick fix` : "Value a portfolio of bonds"}</h1>
        <p>{errors.length ? "Fix the highlighted rows, or value the valid ones now." : "Upload a CSV or paste holdings to see their fair value and range."}</p>
      </div>{mode() === "fixtures" && <span className="sample-tag">Sample data</span>}
    </header>
    <form className="panel batch-editor" data-tour="batch-input" onSubmit={(event) => {
      event.preventDefault();
      if (disabled) return;
      valuation.mutate(request);
    }}>
      <div className="batch-drop" onDragOver={(event) => event.preventDefault()} onDrop={(event) => {
        event.preventDefault();
        void readFile(event.dataTransfer.files[0]);
      }}>
        <div><Upload size={24} aria-hidden="true" /><h2>Drop a CSV file here</h2>
          <p>Two columns: <code>isin, face</code> (₹)</p>
          <input ref={fileInput} hidden type="file" accept=".csv,text/csv" onChange={(event) => {
            void readFile(event.target.files?.[0]); event.target.value = "";
          }} />
          <Button onClick={() => fileInput.current?.click()}>Choose file</Button>
          {fileError && <p role="alert">{fileError}</p>}
        </div>
      </div>
      <div className="batch-paste">
        <div className="card-heading">
          <label className="eyebrow" htmlFor="holdings">Or paste rows</label>
          <div className="batch-actions">
            {rows > 0 && <span aria-live="polite">{count(rows)} rows · {count(errors.length)} need fixing</span>}
            {errors.length > 0 && <label><input type="checkbox" checked={onlyErrors} onChange={(event) => setOnlyErrors(event.target.checked)} /> Show only rows to fix</label>}
          </div>
        </div>
        {!onlyErrors && <textarea id="holdings" value={input} onChange={(event) => { setInput(event.target.value); valuation.reset(); }}
          aria-label="Portfolio holdings CSV" placeholder="isin,face_inr" rows={8} disabled={valuation.isPending} />}
        {errors.length > 0 && <ol className="batch-invalid" aria-label="Rows to fix">{(onlyErrors ? errors.map(({ raw, line }) => ({ raw, line }))
          : input.split(/\r?\n/).map((raw, index) => ({ raw, line: index + 1 })).filter(({ raw }) => raw.trim())).map(({ raw, line }) => {
          const error = errors.find((row) => row.line === line);
          return <li key={line} className={error ? "invalid-row" : undefined}>
            <span className="caption">Line {count(line)}</span><code>{raw}</code>
            {error && <span><TriangleAlert size={13} aria-hidden="true" /> {error.reason}</span>}
          </li>;
        })}</ol>}
        <div className="batch-actions">
          <Button variant="quiet" disabled={valuation.isPending || sample.isPending} onClick={loadSample}>Load sample portfolio</Button>
          <Button type="submit" variant="primary" disabled={disabled}>Value {count(holdings.length)}{errors.length ? " valid" : ""} {holdings.length === 1 ? "bond" : "bonds"}</Button>
        </div>
        {sample.error && <ErrorPanel code="sample_unavailable" message={sample.error.message} onRetry={loadSample} />}
        {(valuation.isPending || valuation.error) && <FixturePanel title="Valuation results" pending={valuation.isPending}
          error={valuation.error}
          retry={() => valuation.mutate(request)} />}
      </div>
    </form>
  </>;
}
