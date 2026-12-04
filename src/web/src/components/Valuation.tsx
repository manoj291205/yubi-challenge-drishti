import { Check, CircleHelp, Eye, Flag, Info, TriangleAlert } from "lucide-react";
import { animate, motion, useMotionValue, useReducedMotion, useTransform } from "motion/react";
import { useEffect, useId, type ReactNode } from "react";
import type { Schema } from "../api/hooks";
import { bp, count, days, intervalLabel, price, range, yieldPct } from "../lib/format";
import { Button } from "./Button";

type Tier = "auto" | "review" | "challenge";
const tiers = {
  auto: { label: "Auto", icon: Check },
  review: { label: "Review", icon: Eye },
  challenge: { label: "Challenge", icon: Flag },
};

export function TierBadge({ tier, size = "md" }: { tier: Tier; size?: "sm" | "md" }) {
  const { label, icon: Icon } = tiers[tier];
  return <span className={`tier tier--${tier} tier--${size}`}><Icon size={15} aria-hidden="true" />{label}</span>;
}

export function PricedLikeBadge({ pricedLike }: { pricedLike: { flag: boolean; actualGrade: string; impliedGrade: string; gapGrades: number } | null }) {
  const tooltip = useId();
  if (pricedLike?.flag === false) return null;
  return <span className={pricedLike ? "priced-like" : "priced-like priced-like--muted"} tabIndex={0} aria-describedby={tooltip}>
    {pricedLike ? <><TriangleAlert size={12} aria-hidden="true" /> Priced like {pricedLike.impliedGrade} <Info size={12} aria-hidden="true" /></> : "Priced like: n/a"}
    <span className="priced-like-tooltip" role="tooltip" id={tooltip}>
      {pricedLike ? `Its spread matches ${pricedLike.impliedGrade}-rated bonds of the same tenor, ${pricedLike.gapGrades} grade(s) worse than its ${pricedLike.actualGrade} rating.` : "Too few comparable trades to judge."}
    </span>
  </span>;
}

export function IntervalStrip({ low, high, point, marker }: {
  low: string;
  high: string;
  point: string;
  marker?: { side: "left" | "right" | "inside"; position?: number; label: string };
}) {
  return <div className="interval-strip" aria-label={`Price interval ${low} to ${high}; point ${point}`}>
    <span className="interval-strip__band" />
    <span className="interval-strip__point" title={`Estimated price ${point}`} />
    {marker && <span className={`interval-strip__marker interval-strip__marker--${marker.side}`} style={marker.side === "inside" && marker.position !== undefined ? { left: `${(29 + marker.position * 42).toFixed(3)}%` } : undefined} aria-label={marker.label}>{marker.label}</span>}
    <div className="interval-strip__labels"><code>{low}</code><code>{high}</code></div>
  </div>;
}

function CountedPrice({ value }: { value: string }) {
  const reduceMotion = useReducedMotion();
  const target = Number(value);
  const canAnimate = Number.isSafeInteger(Math.round(target * 100));
  const current = useMotionValue(canAnimate ? Math.floor(target) : 0);
  const display = useTransform(current, (amount) => price(amount.toFixed(2)));
  const exact = price(value);
  useEffect(() => {
    if (reduceMotion || !canAnimate) return;
    const countUp = animate(current, target, { duration: 0.2, ease: "easeOut" });
    return () => countUp.stop();
  }, [canAnimate, current, reduceMotion, target]);
  return reduceMotion || !canAnimate ? exact : <>
    <motion.span aria-hidden="true">{display}</motion.span>
    <span className="sr-only">{exact}</span>
  </>;
}

export function PriceHero({ point, band, tier, reason }: {
  point: Schema["Valuation"]["point"];
  band: Schema["Band"] | null;
  tier: Tier;
  reason: string;
}) {
  return (
    <section className="bond-price" data-tour="price-hero">
      <h2 className="eyebrow">Fair price today</h2>
      <div className={band ? "price-hero" : "price-hero muted-price"}><span className="rupee">₹</span><CountedPrice value={point.clean_price} /></div>
      {band ? <p>{intervalLabel(band.level)} <code>{range(...band.clean_price)}</code></p> : <p className="no-interval">No interval: not enough comparable trades.</p>}
      <div className="metric-pair">
        <span>Yield <code>{yieldPct(point.yield_pct)}</code></span>
        <span>Spread <code>{bp(point.spread_bp)}</code></span>
      </div>
      <TierBadge tier={tier} />
      <p className="reason">{reason}</p>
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
    ["Own trades", count(ownTrades)],
    ["Days since trade", daysSinceTrade === null ? "Never traded" : days(daysSinceTrade)],
    ["Issuer trades", count(issuerTrades)],
    ["Calibration sample", count(cellSize)],
  ] as const;
  return <dl className="facts">{facts.map(([label, value]) => <div key={label}><dt>{label}</dt><dd><code>{value}</code></dd></div>)}</dl>;
}

export function KpiTile({ label, value, detail }: { label: string; value: string; detail?: string }) {
  return <section className="panel card"><h2>{label}</h2><p className="price-value">{value}</p>{detail && <p>{detail}</p>}</section>;
}

export function ContributionList({ contributions }: Pick<Schema["Valuation"]["explanation"], "contributions">) {
  if (!contributions.length) return <p className="caption">No feature contributions recorded.</p>;
  return <p className="caption">{contributions.slice(0, 3)
    .map(({ feature, value_bp }) => `${feature.replaceAll("_", " ")} ${bp(value_bp, true)}`)
    .join(" · ")}</p>;
}

export function EmptyState({ title, body, action }: { title: string; body: string; action?: ReactNode }) {
  return <section className="panel empty-state">
    <CircleHelp size={24} aria-hidden="true" />
    <h2>{title}</h2>
    <p>{body}</p>
    {action}
  </section>;
}

export function ErrorPanel({ title, code, message, onRetry }: { title?: string; code: string; message: string; onRetry?: () => void }) {
  return <div className="fixture-error" role="alert">
    <TriangleAlert className="state-icon" size={23} aria-hidden="true" />
    {title && <strong>{title}</strong>}
    <code>{code} · {message}</code>
    {onRetry && <Button onClick={onRetry}>Retry</Button>}
  </div>;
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

export function Skeleton({ label, large = false }: { label: string; large?: boolean }) {
  return <div className={large ? "skeleton skeleton--large" : "skeleton"} role="status"><span className="sr-only">{label}</span></div>;
}
