import { useState } from "react";
import { useFixture, useQuoteCheck, useQuoteExamples, type Schema } from "../api/hooks";
import { ApiError, mode as apiMode } from "../api/client";
import { Button } from "../components/Button";
import { FanChart, TradeHistoryChart, WaterfallBar } from "../components/Charts";
import { FixturePanel } from "../components/FixturePanel";
import { ContributionList, EmptyState, ErrorPanel, EvidenceList, PriceHero, PricedLikeBadge, TierBadge } from "../components/Valuation";
import { QuoteVerdict } from "../components/QuoteVerdict";
import { bp, days, horizonDays, offsetPrice, yieldPct } from "../lib/format";
import { useAppState } from "../state/store";

const unavailable = "There is no recorded fixture for this quote. Try the sample quote.";

function BondQuote({ valuation, demoQuote, result, setResult }: {
  valuation: Schema["Valuation"]; demoQuote: boolean; result?: Schema["QuoteCheck"]; setResult: (result?: Schema["QuoteCheck"]) => void;
}) {
  const quoteCheck = useQuoteCheck();
  const examples = useQuoteExamples(valuation.bond.isin).data ?? [];
  const { alpha } = useAppState();
  const [mode, setMode] = useState<"price" | "yield">("yield");
  const [input, setInput] = useState("");
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const upperPrice = valuation.band?.clean_price[1];
  const richExample = demoQuote && apiMode() === "live" && upperPrice !== undefined ? offsetPrice(upperPrice, 10n) : null;
  async function check(inputValue: string, inputMode: "price" | "yield") {
    setResult(undefined);
    const trimmed = inputValue.trim();
    const value = Number(trimmed);
    if (!Number.isFinite(value) || value <= 0) { setError("Enter a positive quote."); return; }
    const cleanPrice = /^\d+(?:\.\d+)?$/.test(trimmed) ? trimmed : String(value);
    setError("");
    setPending(true);
    try {
      setResult(await quoteCheck.mutateAsync({
        isin: valuation.bond.isin, date: valuation.meta.as_of,
        alpha: alpha ?? undefined,
        ...(inputMode === "price" ? { clean_price: cleanPrice } : { yield_pct: value }),
      }));
    }
    catch (failure) { setError(failure instanceof Error ? failure.message : unavailable); }
    finally { setPending(false); }
  }

  return <section className="quote-card" data-tour="quote">
    <div className="card-heading"><h2 className="eyebrow">Is this quote fair?</h2>
      <div className="quote-mode" role="group" aria-label="Quote type">{(["price", "yield"] as const).map((key) =>
        <Button key={key} disabled={pending} aria-pressed={mode === key} onClick={() => { setMode(key); setInput(""); setResult(undefined); setError(""); }}>{key === "price" ? "Price" : "YTM"}</Button>)}</div>
    </div>
    <form className="quote-form" onSubmit={(event) => { event.preventDefault(); void check(input, mode); }}>
      <input aria-label={mode === "price" ? "Quoted price" : "Quoted yield (%)"} inputMode="decimal" disabled={pending} value={input} onChange={(event) => { setInput(event.target.value); setResult(undefined); setError(""); }} />
      <Button variant="primary" type="submit" disabled={pending}>Check</Button>
    </form>
    {richExample !== null && <Button className="tour-quote-button" disabled={pending} onClick={() => {
      setMode("price");
      setInput(richExample);
      void check(richExample, "price");
    }}>Check a rich quote</Button>}
    {examples.some(({ verdict }) => verdict !== "no_band") && <div className="quote-examples" aria-label="Sample quotes">
      {examples.filter(({ verdict }) => verdict !== "no_band").map(({ verdict, quote }) => {
        const inputMode = quote.input === "clean_price" ? "price" : "yield";
        const amount = inputMode === "price" ? quote.clean_price : String(quote.yield_pct);
        return <Button key={verdict} disabled={pending} onClick={() => {
          setMode(inputMode);
          setInput(amount);
          void check(amount, inputMode);
        }}>{verdict[0].toUpperCase() + verdict.slice(1)} example</Button>;
      })}
    </div>}
    {error && <p role="alert">{error}</p>}
    {!result && !valuation.band && <p className="quote-result quote-result--no_band">— No band · No range to check against. Get a second quote.</p>}
    {result && <QuoteVerdict quote={result} />}
  </section>;
}

function TradeHistory({ isin }: { isin: string }) {
  const history = useFixture<"BondHistory">(`/bonds/${isin}/history`, false);
  const series = history.data;
  const fixtureMissing = history.error && "status" in history.error && history.error.status === 404;
  return <section>
    <FixturePanel title="Trades vs past intervals" pending={history.isPending} error={fixtureMissing ? null : history.error} retry={() => void history.refetch()}>
      {series ? <TradeHistoryChart history={series} /> : <p>No trade history is available for this bond.</p>}
    </FixturePanel>
  </section>;
}

export function Bond({ isin, asOf, openSearch, demoQuote = false }: {
  isin: string | null; asOf: string; openSearch: () => void; demoQuote?: boolean;
}) {
  const { alpha } = useAppState();
  const market = useFixture<"MarketOverview">(isin || !asOf ? null : `/market/overview?date=${asOf}`);
  const chosen = isin ?? market.data?.top_movers[0]?.isin;
  const valuationParams = new URLSearchParams({ date: asOf });
  if (alpha !== null) valuationParams.set("alpha", String(alpha));
  const valuation = useFixture<"Valuation">(chosen && asOf ? `/bonds/${chosen}/valuation?${valuationParams}` : null, false);
  const bondValuation = valuation.data;
  if (!bondValuation) {
    const error = valuation.error ?? market.error;
    if (!chosen && market.isSuccess) return <EmptyState title="Find a bond" body="The market snapshot has no featured bonds." action={<Button onClick={openSearch}>Search bonds</Button>} />;
    if (error && "status" in error && error.status === 404) return <EmptyState title={`No ${apiMode() === "fixtures" ? "sample " : ""}valuation for ${chosen ?? "this bond"}`} body={error.message} action={<Button onClick={openSearch}>Check another bond</Button>} />;
    const retry = () => void (chosen ? valuation.refetch() : market.refetch());
    return <>
      <header className="page-heading">
        <div><h1>Bond valuation</h1>{chosen && <code>{chosen}</code>}</div>
        <Button onClick={openSearch}>Check another bond</Button>
      </header>
      {error ? <section className="panel standalone-error">
        <ErrorPanel title="Could not price this bond" code={error instanceof ApiError ? error.code : "fixture_error"}
          message={error.message} onRetry={retry} />
      </section> : <div className="bond-card card-row panel-state-grid">
        {["Fair price today", "Why this price", "What this is based on"].map((title) =>
          <section key={title}><FixturePanel title={title} pending error={null} retry={retry} large /></section>)}
      </div>}
      {!error && <div className="bond-detail-row panel-state-grid">
        {["Price range ahead", "Is this quote fair?"].map((title) => <section key={title} className="panel">
          <FixturePanel title={title} pending error={null} retry={retry} large />
        </section>)}
      </div>}
    </>;
  }
  return <BondValuationView key={`${bondValuation.bond.isin}:${asOf}:${bondValuation.meta.config_hash}:${alpha}`}
    valuation={bondValuation} openSearch={openSearch} demoQuote={demoQuote} />;
}

function BondValuationView({ valuation: bondValuation, openSearch, demoQuote }: {
  valuation: Schema["Valuation"]; openSearch: () => void; demoQuote: boolean;
}) {
  const [quote, setQuote] = useState<Schema["QuoteCheck"]>();
  const { bond, band, point, tier, tier_reason, evidence, cell, explanation, fan, priced_like } = bondValuation;
  const start = explanation.has_anchor ? explanation.last_spread_bp ?? explanation.anchor_bp : explanation.anchor_bp;
  const steps = [
    { label: explanation.has_anchor ? "Last trade" : "Cohort median", start: 0, end: start },
    { label: "Market move", start, end: explanation.anchor_bp },
    { label: "Model adjustment", start: explanation.anchor_bp, end: point.spread_bp },
    { label: "Fair spread today", start: 0, end: point.spread_bp },
  ];
  const fanPoints = fan.map(({ horizon_days, band: horizon }) => ({
    day: horizon_days,
    band: horizon?.clean_price ?? null,
  }));
  const end = fan.filter(({ band }) => band !== null).at(-1);
  const missingHorizons = fanPoints.filter(({ band }) => band === null);
  return <>
    <header className="page-heading">
      <div><h1>{bond.issuer} {yieldPct(bond.coupon_pct)} {bond.maturity_date.slice(0, 4)}</h1>
        <p><button className="tertiary" onClick={() => void navigator.clipboard.writeText(bond.isin)} aria-label={`Copy ISIN ${bond.isin}`}><code>{bond.isin}</code></button> · {bond.sector} · Rated <strong>{bond.rating}</strong>{" "}
          <PricedLikeBadge pricedLike={priced_like && { flag: priced_like.flag, actualGrade: priced_like.actual_grade, impliedGrade: priced_like.implied_grade, gapGrades: priced_like.gap_grades }} /> · {evidence.days_since_trade === null ? "Never traded" : evidence.days_since_trade === 0 ? "Last traded today" : `Last traded ${days(evidence.days_since_trade)} ago`}</p>
      </div>
      <div><Button onClick={openSearch}>Check another bond</Button>{apiMode() === "fixtures" && <span className="sample-tag">Sample data</span>}</div>
    </header>
    <div className="bond-card card-row">
      <PriceHero point={point} band={band} tier={tier} reason={tier_reason} quote={quote} />
      <section className="waterfall-panel" data-tour="waterfall">
        <div className="eyebrow">Why this price</div>
        <h2>{explanation.has_anchor ? "From last trade to fair spread today" : "From comparable bonds to fair spread today"}</h2>
        <WaterfallBar steps={steps} />
        <div className="waterfall-steps">{steps.map((step, index) => <div key={step.label}><strong>{step.label}</strong><code>{bp(step.end - step.start, index === 1 || index === 2)}</code></div>)}</div>
        <ContributionList contributions={explanation.contributions} />
      </section>
      <section className="evidence-panel" data-tour="evidence">
        <h2 className="eyebrow">What this is based on</h2>
        <EvidenceList ownTrades={evidence.own_trades} daysSinceTrade={evidence.days_since_trade} issuerTrades={evidence.issuer_trades} cellSize={evidence.cell_n} />
        <p className="caption">{cell.rating_bucket} · {cell.staleness_bucket}{cell.merged_into && <> · merged into {cell.merged_into}</>}</p>
        <p className="footnote">More trades mean a higher tier, not a more accurate price.</p>
      </section>
    </div>
    <div className="bond-detail-row">
      <div className="bond-card charts-row">
        <section data-tour="fan"><div className="card-heading"><h2 className="eyebrow">Price range ahead</h2>
          {end && <TierBadge tier={tier} size="sm" />}</div>
          {end ? <FanChart points={fanPoints} point={point.clean_price} tier={tier} /> :
            <div className="range-empty"><strong>No range to show yet</strong><p>We draw an interval when enough trades back it.</p></div>}
          {missingHorizons.length > 0 && <p className="caption">
            {missingHorizons.map(({ day }) => `${horizonDays(day)}: no band`).join(" · ")}
          </p>}
        </section>
        <TradeHistory isin={bond.isin} />
      </div>
      <BondQuote valuation={bondValuation} demoQuote={demoQuote} result={quote} setResult={setQuote} />
    </div>
  </>;
}
