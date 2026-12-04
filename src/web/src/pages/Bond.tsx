import { useState } from "react";
import { useFixture, type Schema } from "../api/hooks";
import { fixture } from "../api/fixtures";
import { Button } from "../components/Button";
import { Chart, FanChart, WaterfallBar } from "../components/Charts";
import { FixturePanel } from "../components/FixturePanel";
import { EmptyState, EvidenceList, IntervalStrip, PricedLikeBadge, TierBadge } from "../components/Valuation";
import { bp, days, price, range, yieldPct } from "../lib/format";

const featuredBond = "INE9Q1A07NN2";
const unavailable = "There is no recorded fixture for this quote. Try the sample quote.";

export async function recordedQuote(valuation: Schema["Valuation"], mode: "price" | "yield", value: number) {
  if (!valuation.band) {
    const response = await fixture<Schema["QuoteCheck"]>("quote_check_no_band");
    if (response.isin === valuation.bond.isin) return response;
  }
  const request = await fixture<Schema["QuoteCheckIn"]>("quote_check_in");
  const matches = request.isin === valuation.bond.isin &&
    (mode === "yield" ? request.yield_pct === value : request.clean_price != null && Number(request.clean_price) === value);
  if (matches) return fixture<Schema["QuoteCheck"]>("quote_check_rich");
  throw new Error(unavailable);
}

function BondQuote({ valuation }: { valuation: Schema["Valuation"] }) {
  const [mode, setMode] = useState<"price" | "yield">("yield");
  const [input, setInput] = useState("");
  const [result, setResult] = useState<Schema["QuoteCheck"]>();
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const band = result?.band;
  async function check(value: number, inputMode: "price" | "yield") {
    setResult(undefined);
    if (!Number.isFinite(value) || value <= 0) { setError("Enter a positive quote."); return; }
    setError("");
    setPending(true);
    try { setResult(await recordedQuote(valuation, inputMode, value)); }
    catch (failure) { setError(failure instanceof Error ? failure.message : unavailable); }
    finally { setPending(false); }
  }

  return <section className="quote-card" data-tour="quote">
    <div className="card-heading"><h2 className="eyebrow">Is this quote fair?</h2>
      <div className="quote-mode" role="group" aria-label="Quote type">{(["price", "yield"] as const).map((key) =>
        <Button key={key} disabled={pending} aria-pressed={mode === key} onClick={() => { setMode(key); setInput(""); setResult(undefined); setError(""); }}>{key === "price" ? "Price" : "YTM"}</Button>)}</div>
    </div>
    <form className="quote-form" onSubmit={(event) => { event.preventDefault(); void check(Number(input), mode); }}>
      <input aria-label={mode === "price" ? "Quoted price" : "Quoted yield (%)"} inputMode="decimal" disabled={pending} value={input} onChange={(event) => { setInput(event.target.value); setResult(undefined); setError(""); }} />
      <Button variant="primary" type="submit" disabled={pending}>Check</Button>
    </form>
    {valuation.bond.isin === featuredBond && !result && <button className="tertiary" disabled={pending} onClick={() => {
      void fixture<Schema["QuoteCheckIn"]>("quote_check_in").then((request) => {
        if (request.yield_pct == null) return;
        setMode("yield"); setInput(String(request.yield_pct)); void check(request.yield_pct, "yield");
      });
    }}>Check sample quote</button>}
    {error && <p role="alert">{error}</p>}
    {!result && !valuation.band && <p className="quote-result quote-result--no_band">— No band · No range to check against. Get a second quote.</p>}
    {result && <div role="status">
      {band && <IntervalStrip low={price(band.clean_price[0])} high={price(band.clean_price[1])} point={price(result.point.clean_price)} marker={{ side: result.verdict === "rich" ? "right" : result.verdict === "cheap" ? "left" : "inside", label: `Quote ${price(result.quote.clean_price)}` }} />}
      <p className={`quote-result quote-result--${result.verdict}`}><strong>{({ rich: "↑ Rich", cheap: "↓ Cheap", inside: "✓ Inside", no_band: "— No band" })[result.verdict]}</strong>{result.gap_bp !== null && <> · <code>{bp(result.gap_bp, true)}</code></>}</p>
      <p>{result.verdict === "rich" ? `This quote is ${bp(Math.abs(result.gap_bp ?? 0))} rich: you would overpay.` : result.verdict === "cheap" ? `This quote is ${bp(Math.abs(result.gap_bp ?? 0))} cheap versus the interval.` : result.verdict === "inside" ? "This quote is inside the interval." : "Not enough comparable trades to judge this quote. Get a second quote."}</p>
      {result.priced_like && result.priced_like.actual_grade !== result.priced_like.implied_grade && <p>This quote prices a {result.priced_like.actual_grade} bond like {result.priced_like.implied_grade}.</p>}
    </div>}
  </section>;
}

function TradeHistory({ isin }: { isin: string }) {
  const history = useFixture<"BondHistory">(`/bonds/${isin}/history`, false);
  const series = history.data;
  const fixtureMissing = history.error && "status" in history.error && history.error.status === 404;
  return <section>
    <FixturePanel title="Trades vs past intervals" pending={history.isPending} error={fixtureMissing ? null : history.error} retry={() => void history.refetch()}>
      {series?.trades.length ? <Chart label="Historical trades and spread intervals" option={{
        grid: { left: 6, right: 40, top: 8, bottom: 25 },
        xAxis: { type: "time", splitLine: { show: false } },
        yAxis: { type: "value", position: "right", scale: true },
        series: [
          { type: "line", stack: "range", symbol: "none", lineStyle: { opacity: 0 }, data: series.bands.map((band) => [band.date, band.lower_bp]) },
          { type: "line", stack: "range", symbol: "none", lineStyle: { opacity: 0 }, areaStyle: { color: "#D5E5FD" }, data: series.bands.map((band) => [band.date, band.upper_bp - band.lower_bp]) },
          { type: "line", symbol: "none", lineStyle: { color: "#2B7EF7" }, data: series.bands.map((band) => [band.date, band.median_bp]) },
          { type: "scatter", data: series.trades.map((trade, index) => ({ value: [trade.trade_ts, trade.spread_bp], itemStyle: {
            color: index === series.trades.length - 1 ? "#F86147" : trade.eligible ? "#78716C" : "#FFFFFF",
            borderColor: "#78716C", borderWidth: trade.eligible ? 0 : 1,
          } })) },
        ],
      }} /> : <p>No recorded trade history for this sample bond.</p>}
    </FixturePanel>
  </section>;
}

export function Bond({ isin, asOf, openSearch }: { isin: string | null; asOf: string; openSearch: () => void }) {
  const market = useFixture<"MarketOverview">(isin ? null : `/market/overview?date=${asOf}`);
  const chosen = isin ?? market.data?.top_movers.find((mover) => mover.isin === featuredBond)?.isin ?? market.data?.top_movers[0]?.isin;
  const valuation = useFixture<"Valuation">(chosen ? `/bonds/${chosen}/valuation?date=${asOf}` : null, false);
  const bondValuation = valuation.data;
  if (!bondValuation) {
    const error = valuation.error ?? market.error;
    if (error && "status" in error && error.status === 404) return <EmptyState title={`No sample valuation for ${chosen ?? "this bond"}`} body={error.message} action={<Button onClick={openSearch}>Check another bond</Button>} />;
    return <div className="bond-card card-row">{["Fair price today", "Why this price", "What this is based on"].map((title) =>
      <section key={title}><FixturePanel title={title} pending={!error} error={error} retry={() => void (chosen ? valuation.refetch() : market.refetch())} /></section>)}</div>;
  }
  const { bond, band, point, tier, tier_reason, evidence, cell, explanation, fan, priced_like } = bondValuation;
  const start = explanation.has_anchor ? explanation.last_spread_bp ?? explanation.anchor_bp : explanation.anchor_bp;
  const steps = [
    { label: explanation.has_anchor ? "Last trade" : "Cohort median", start: 0, end: start },
    { label: "Market move", start, end: explanation.anchor_bp },
    { label: "Model adjustment", start: explanation.anchor_bp, end: point.spread_bp },
    { label: "Fair spread today", start: 0, end: point.spread_bp },
  ];
  const fanPoints = fan.flatMap(({ horizon_days, band: horizon }) =>
    horizon ? [{ day: horizon_days, low: Number(horizon.clean_price[0]), high: Number(horizon.clean_price[1]) }] : []);
  const end = fan.at(-1);
  return <>
    <header className="page-heading">
      <div><h1>{bond.issuer} {yieldPct(bond.coupon_pct)} {bond.maturity_date.slice(0, 4)}</h1>
        <p><button className="tertiary" onClick={() => void navigator.clipboard.writeText(bond.isin)} aria-label={`Copy ISIN ${bond.isin}`}><code>{bond.isin}</code></button> · {bond.sector} · Rated <strong>{bond.rating}</strong>{" "}
          <PricedLikeBadge pricedLike={priced_like && { flag: priced_like.flag, actualGrade: priced_like.actual_grade, impliedGrade: priced_like.implied_grade, gapGrades: priced_like.gap_grades }} /> · {evidence.days_since_trade === null ? "Never traded" : evidence.days_since_trade === 0 ? "Last traded today" : `Last traded ${days(evidence.days_since_trade)} ago`}</p>
      </div>
      <div><Button onClick={openSearch}>Check another bond</Button><span className="sample-tag">Sample data</span></div>
    </header>
    <div className="bond-card card-row">
      <section className="bond-price" data-tour="price-hero">
        <h2 className="eyebrow">Fair price today</h2>
        <div className={band ? "price-hero" : "price-hero muted-price"}><span className="rupee">₹</span>{price(point.clean_price)}</div>
        {band ? <p>{Math.round(band.level * 100)}% interval <code>{range(...band.clean_price)}</code></p> : <p className="no-interval">No interval: not enough comparable trades.</p>}
        <div className="metric-pair"><span>Yield <code>{yieldPct(point.yield_pct)}</code></span><span>Spread <code>{bp(point.spread_bp)}</code></span></div>
        <TierBadge tier={tier} /><p className="reason">{tier_reason}</p>
      </section>
      <section className="waterfall-panel" data-tour="waterfall">
        <div className="eyebrow">Why this price</div>
        <h2>{explanation.has_anchor ? "From last trade to fair spread today" : "From comparable bonds to fair spread today"}</h2>
        <WaterfallBar steps={steps} />
        <div className="waterfall-steps">{steps.map((step, index) => <div key={step.label}><strong>{step.label}</strong><code>{bp(step.end - step.start, index === 1 || index === 2)}</code></div>)}</div>
        <p className="caption">{explanation.contributions.slice(0, 3).map((factor) => `${factor.feature.replaceAll("_", " ")} ${bp(factor.value_bp, true)}`).join(" · ")}</p>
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
        <section data-tour="fan"><h2 className="eyebrow">Price range ahead</h2>
          <p>{end?.band ? `Widens to ${range(...end.band.clean_price)} if untraded for ${end.horizon_days} days.` : "Not enough comparable trades to show forecast intervals."}</p>
          {fanPoints.length > 0 ? <FanChart points={fanPoints} point={Number(point.clean_price)} /> :
            <div className="range-empty"><strong>No range to show yet</strong><p>We draw an interval when enough trades back it.</p></div>}
        </section>
        {band && <TradeHistory isin={bond.isin} />}
      </div>
      <BondQuote key={bond.isin} valuation={bondValuation} />
    </div>
  </>;
}
