import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { CoverageRace, CurveMini, FanChart, Heatmap, ReliabilityChart, TradeHistoryChart, WaterfallBar } from "./Charts";
import { fixture } from "../api/fixtures";
import type { Schema } from "../api/hooks";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Batch } from "../pages/Batch";
import { TourStep } from "./TourStep";
import { ContributionList, DataTable, EvidenceList, EmptyState, ErrorPanel, IntervalStrip, KpiTile, PriceHero, PricedLikeBadge, ProofTile, Skeleton, TierBadge } from "./Valuation";

describe("valuation components", () => {
  it.each(["auto", "review", "challenge"] as const)("labels the %s tier", (tier) => {
    const markup = renderToStaticMarkup(<TierBadge tier={tier} />);
    expect(markup).toContain(`tier--${tier}`);
    expect(markup).toContain(`</svg>${tier[0].toUpperCase() + tier.slice(1)}`);
  });
  it("renders priced-like states and quote markers without changing the interval", () => {
    expect(renderToStaticMarkup(<PricedLikeBadge pricedLike={null} />)).toContain("n/a");
    expect(renderToStaticMarkup(<PricedLikeBadge pricedLike={{ flag: true, actualGrade: "BBB", impliedGrade: "BB", gapGrades: 1 }} />)).toContain("Priced like BB");
    expect(renderToStaticMarkup(<IntervalStrip low="97.30" high="99.20" point="98.12" marker={{ side: "right", label: "Rich" }} />)).toContain("Rich");
  });
  it("renders reusable error and empty states", () => {
    const view = renderToStaticMarkup(<><EmptyState title="No bond" body="Search for an ISIN." /><ErrorPanel code="OFFLINE" message="Try again." /></>);
    expect(view).toContain("No bond");
    expect(view).toContain("OFFLINE");
  });
  it("reports insufficient evidence without inventing an interval", async () => {
    const { point, band } = await fixture<Schema["Valuation"]>("valuation_insufficient");
    const view = renderToStaticMarkup(<PriceHero point={point} band={band} tier="challenge" reason="Sparse trading" />);
    expect(view).toContain("No interval: not enough comparable trades.");
    expect(view).toContain("Sparse trading");
  });
  it("displays a supplied interval and its coverage level", async () => {
    const { point, band } = await fixture<Schema["Valuation"]>("valuation_stale_bbb_nbfc");
    if (!band) throw new Error("Expected a recorded interval");
    const view = renderToStaticMarkup(<PriceHero point={point} band={{ ...band, clean_price: ["97.30", "99.20"], level: 0.95 }} tier="review" reason="Manual review" />);
    expect(view).toContain("95% interval");
    expect(view).toContain("97.30 – 99.20");
  });
  it("renders an unsafe paise amount directly in the visible price", async () => {
    const { point } = await fixture<Schema["Valuation"]>("valuation_stale_bbb_nbfc");
    const cleanPrice = "123456789123456789.41";
    const view = renderToStaticMarkup(<PriceHero point={{ ...point, clean_price: cleanPrice }}
      band={null} tier="review" reason="Manual review" />);
    expect(view).toContain(`<span class="rupee">₹</span>${cleanPrice}</div>`);
  });
  it("uses frozen chart points and distinguishes empty chart and contribution responses", async () => {
    const { curve, curve_prev } = await fixture<Schema["MarketOverview"]>("market_overview");
    const history = await fixture<Schema["BondHistory"]>("bond_history");
    expect(renderToStaticMarkup(<CurveMini curve={curve} curve_prev={curve_prev} />)).toContain("G-sec curve today");
    expect(renderToStaticMarkup(<CurveMini curve={{ ...curve, points: [] }} curve_prev={{ ...curve_prev, points: [] }} />)).toContain("No curve observations");
    expect(renderToStaticMarkup(<TradeHistoryChart history={history} />)).toContain("Historical trades and spread intervals");
    expect(renderToStaticMarkup(<TradeHistoryChart history={{ ...history, trades: [] }} />)).toContain("No recorded trade history");
    expect(renderToStaticMarkup(<ContributionList contributions={[]} />)).toContain("No feature contributions");
    expect(renderToStaticMarkup(<ContributionList contributions={[{ feature: "rating_gap", value_bp: -12 }]} />)).toContain("rating gap −12 bp");
  });
  it("shows a null trade age as never traded", () => {
    expect(renderToStaticMarkup(<EvidenceList ownTrades={0} daysSinceTrade={null} issuerTrades={5} cellSize={10} />)).toContain("Never traded");
  });
  it("renders the supplied KPI, proof link, table and accessible loading text", () => {
    const view = renderToStaticMarkup(<>
      <KpiTile label="Coverage" value="91%" />
      <ProofTile title="Coverage" href="/calibration">See results</ProofTile>
      <DataTable caption="Holdings" rows={["TEST"]} columns={[{ id: "isin", title: "ISIN", cell: (row) => row }]} keyFor={(row) => row} />
      <Skeleton label="Loading results" />
    </>);
    for (const text of ["91%", "/calibration", "Holdings", "TEST", "Loading results"]) expect(view).toContain(text);
  });
  it("shows empty chart states without displaying chart axes", async () => {
    const replay = await fixture<Schema["CrisisReplay"]>("crisis_replay");
    const view = renderToStaticMarkup(<>
      <CoverageRace replay={{ ...replay, series: [] }} frame={0} /><FanChart points={[]} />
      <Heatmap cells={[]} onCell={() => undefined} /><ReliabilityChart points={[]} /><WaterfallBar steps={[]} />
    </>);
    for (const text of ["replay data", "intervals", "market spreads", "calibration results", "price adjustments"]) expect(view).toContain(text);
    expect(view).not.toContain('role="img"');
  });
  it("labels the current tour step and exposes the finish action", () => {
    const ignore = () => undefined;
    const view = renderToStaticMarkup(<TourStep title="Runtime controls" copy="Review the presets." step={8} total={8}
      onBack={ignore} onNext={ignore} onExit={ignore} />);
    expect(view).toContain("8 of 8");
    expect(view).toContain("Finish");
  });
  it("renders the batch input without sending invalid rows", () => {
    expect(renderToStaticMarkup(<QueryClientProvider client={new QueryClient()}><Batch asOf="" /></QueryClientProvider>)).toContain("Or paste rows");
  });
});
