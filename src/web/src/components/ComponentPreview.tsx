import { CoverageRace, FanChart, Heatmap, ReliabilityChart, WaterfallBar } from "./Charts";
import { DataTable, Skeleton, TierBadge } from "./Valuation";

export function ComponentPreview() {
  return (
    <div className="evidence-grid">
      <section className="panel card">
        <h2>Decision tiers</h2>
        <div className="tier-reason"><TierBadge tier="auto" /><TierBadge tier="review" /><TierBadge tier="challenge" /></div>
      </section>
      <section className="panel card">
        <h2>Loading state</h2>
        <Skeleton label="Loading valuation data" />
      </section>
      <section className="panel card">
        <h2>Portfolio results</h2>
        <DataTable<string> caption="Portfolio results" rows={[]} columns={[{ id: "isin", title: "ISIN", cell: (row) => row }]} keyFor={(row) => row} />
      </section>
      <section className="panel card"><h2>Price intervals</h2><FanChart points={[]} /></section>
      <section className="panel card"><h2>Spread adjustments</h2><WaterfallBar steps={[]} /></section>
      <section className="panel card"><h2>Market heatmap</h2><Heatmap cells={[]} onCell={() => undefined} /></section>
      <section className="panel card"><h2>Reliability</h2><ReliabilityChart points={[]} /></section>
      <section className="panel card"><h2>Rolling coverage</h2><CoverageRace points={[]} target={0} shockDate="" /></section>
    </div>
  );
}
