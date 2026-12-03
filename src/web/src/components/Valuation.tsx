import { Check, Eye, Flag } from "lucide-react";
import type { ReactNode } from "react";

type Tier = "auto" | "review" | "challenge";
const tiers = {
  auto: { label: "Auto", icon: Check },
  review: { label: "Review", icon: Eye },
  challenge: { label: "Challenge", icon: Flag },
};

export function TierBadge({ tier }: { tier: Tier }) {
  const { label, icon: Icon } = tiers[tier];
  return <span className={`tier tier--${tier}`}><Icon size={15} aria-hidden="true" />{label}</span>;
}

export function PriceHero({ price, band, yieldPct, tier, reason }: {
  price: string;
  band: { low: string; high: string; level: number } | null;
  yieldPct: string;
  tier: Tier;
  reason: string;
}) {
  return (
    <section className="panel card">
      <h2>Estimated clean price</h2>
      <p className="price-value">{price}</p>
      <p>{band ? <><strong>{band.level}% interval</strong> <code>{band.low} – {band.high}</code></> : "No interval: not enough comparable trades."}</p>
      <p>Yield <code>{yieldPct}</code></p>
      <div className="tier-reason"><TierBadge tier={tier} /><span>{reason}</span></div>
    </section>
  );
}

export function EvidenceList({ ownTrades, daysSinceTrade, issuerTrades, cellSize }: {
  ownTrades: number;
  daysSinceTrade: number | null;
  issuerTrades: number;
  cellSize: number;
}) {
  const facts = [
    ["Own trades", ownTrades],
    ["Days since trade", daysSinceTrade ?? "Never traded"],
    ["Issuer trades", issuerTrades],
    ["Calibration sample", cellSize],
  ] as const;
  return <dl className="facts">{facts.map(([label, value]) => <div key={label}><dt>{label}</dt><dd><code>{value}</code></dd></div>)}</dl>;
}

export function KpiTile({ label, value, detail }: { label: string; value: string; detail?: string }) {
  return <section className="panel card"><h2>{label}</h2><p className="price-value">{value}</p>{detail && <p>{detail}</p>}</section>;
}

export function ProofTile({ title, children, href, onClick }: {
  title: string;
  children: ReactNode;
  href: string;
  onClick?: React.MouseEventHandler<HTMLAnchorElement>;
}) {
  return <a className="panel evidence" href={href} onClick={onClick}><strong>{title}</strong><span>{children}</span></a>;
}

export function DataTable<Row>({ caption, columns, rows, keyFor }: {
  caption: string;
  columns: readonly { id: string; title: string; cell: (row: Row) => ReactNode }[];
  rows: readonly Row[];
  keyFor: (row: Row) => string;
}) {
  if (!rows.length) return <p>No rows available.</p>;
  return (
    <div className="table-scroll">
      <table>
        <caption>{caption}</caption>
        <thead><tr>{columns.map(({ id, title }) => <th key={id} scope="col">{title}</th>)}</tr></thead>
        <tbody>{rows.map((row) => <tr key={keyFor(row)}>{columns.map(({ id, cell }) => <td key={id}>{cell(row)}</td>)}</tr>)}</tbody>
      </table>
    </div>
  );
}

export function Skeleton({ label }: { label: string }) {
  return <div className="skeleton" role="status"><span className="sr-only">{label}</span></div>;
}
