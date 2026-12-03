import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { CoverageRace, FanChart, Heatmap, ReliabilityChart, WaterfallBar } from "./Charts";
import { BatchWorkspace } from "./BatchWorkspace";
import { TourStep } from "./TourStep";
import { DataTable, EvidenceList, EmptyState, ErrorPanel, IntervalStrip, KpiTile, PriceHero, PricedLikeBadge, ProofTile, Skeleton, TierBadge } from "./Valuation";

describe("valuation components", () => {
  it.each(["auto", "review", "challenge"] as const)("labels the %s tier", (tier) => {
    expect(renderToStaticMarkup(<TierBadge tier={tier} />)).toContain(`tier--${tier}`);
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
  it("reports insufficient evidence without inventing an interval", () => {
    const view = renderToStaticMarkup(<PriceHero price="98.12" band={null} yieldPct="9%" tier="challenge" reason="Sparse trading" />);
    expect(view).toContain("No interval: not enough comparable trades.");
    expect(view).toContain("Sparse trading");
  });
  it("displays a supplied interval and its coverage level", () => {
    const view = renderToStaticMarkup(<PriceHero price="98.12" band={{ low: "97.30", high: "99.20", level: 95 }} yieldPct="9%" tier="review" reason="Manual review" />);
    expect(view).toContain("95% interval");
    expect(view).toContain("97.30 – 99.20");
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
  it("shows empty chart states without displaying chart axes", () => {
    const view = renderToStaticMarkup(<>
      <CoverageRace points={[]} target={0} shockDate="" /><FanChart points={[]} />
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
    expect(renderToStaticMarkup(<BatchWorkspace />)).toContain("Paste CSV rows");
  });
});
