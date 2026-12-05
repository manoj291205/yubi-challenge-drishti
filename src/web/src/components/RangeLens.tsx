import type { CSSProperties } from "react";
import type { Schema } from "../api/hooks";
import { bp, price, rupees } from "../lib/format";

type AxisValue = string | number;
export type LensBand = readonly [AxisValue, AxisValue];
type LensAxis = (value: AxisValue) => number;
type LensTone = NonNullable<Schema["BatchRow"]["tier"]> | "tracker" | "fixed" | "neutral";

function decimalParts(value: AxisValue) {
  const [mantissa, exponent = "0"] = String(value).toLowerCase().split("e");
  const [whole, fraction = ""] = mantissa.split(".");
  return { integer: BigInt(whole + fraction), places: fraction.length - Number(exponent) };
}

function scaled(value: ReturnType<typeof decimalParts>, places: number) {
  return value.integer * 10n ** BigInt(places - value.places);
}

export function lensAxis(values: readonly AxisValue[]): LensAxis {
  const decimals = values.map(decimalParts);
  const places = decimals.reduce((max, value) => Math.max(max, value.places), 0);
  let lower: bigint | undefined;
  let upper: bigint | undefined;
  for (const value of decimals) {
    const integer = scaled(value, places);
    if (lower === undefined || integer < lower) lower = integer;
    if (upper === undefined || integer > upper) upper = integer;
  }
  if (lower === undefined || upper === undefined || lower === upper) return () => 0.5;
  const origin = lower;
  const span = upper - lower;
  return (value) => {
    const decimal = decimalParts(value);
    const precision = Math.max(places, decimal.places);
    const factor = 10n ** BigInt(precision - places);
    return Number((scaled(decimal, precision) - origin * factor) * 1_000_000_000n / (span * factor)) / 1_000_000_000;
  };
}

export type LensQuote = Pick<Schema["QuoteCheck"], "verdict" | "band_position" | "quote">;

type LensProps = {
  label: string;
  band: LensBand | null;
  point?: AxisValue;
  axis?: LensAxis;
  unit?: "price" | "inr" | "inr-crore" | "spread" | "width";
  tone?: LensTone;
  size?: "hero" | "inline" | "mini";
  quote?: LensQuote;
  trades?: readonly number[];
  animate?: boolean;
};

export function RangeLens({
  label, band, point, axis, unit = "price", tone = "neutral", size = "hero", quote, trades = [], animate = true,
}: LensProps) {
  const width = size === "hero" ? 260 : size === "inline" ? 124 : 48;
  const height = size === "hero" ? 42 : size === "inline" ? 25 : 18;
  const middle = height / 2;
  const padding = size === "mini" ? 2 : 12;
  const showQuote = band && quote && quote.verdict !== "no_band";
  const quotePrice = showQuote ? quote.quote.clean_price : undefined;
  const values = [...(band ?? []), ...trades];
  if (point !== undefined) values.push(point);
  if (quotePrice !== undefined) values.push(quotePrice);
  const scale = axis ?? lensAxis(values);
  const x = (value: AxisValue) => padding + scale(value) * (width - padding * 2);
  const left = band ? x(band[0]) : undefined;
  const right = band ? x(band[1]) : undefined;
  const pupil = point === undefined ? undefined : x(point);
  const isRupees = unit === "inr" || unit === "inr-crore";
  const format = (value: AxisValue) => isRupees ? rupees(String(value), unit === "inr-crore" ? "crore" : "full")
    : unit === "price" ? price(String(value)) : bp(Number(value));
  const hasBand = left !== undefined && right !== undefined;
  const midpoint = hasBand ? (left + right) / 2 : width / 2;
  const centerPercent = midpoint / width * 100;
  const pricePositions = hasBand && size === "hero" && (unit === "price" || unit === "spread")
    ? [Math.max(0, Math.min(left / width * 100, centerPercent - 13, 74)),
      Math.min(100, Math.max(right / width * 100, centerPercent + 13, 26))]
    : undefined;
  const arcDepth = hasBand ? Math.min(middle - 2, (right - left) * 0.24) : 0;
  const opening = hasBand ? `M ${left} ${middle} Q ${midpoint} ${middle - arcDepth * 2} ${right} ${middle} Q ${midpoint} ${middle + arcDepth * 2} ${left} ${middle} Z` : undefined;
  let marker: number | undefined;
  if (showQuote && hasBand && quotePrice !== undefined) {
    const quotedX = x(quotePrice);
    if (quote.verdict === "rich") marker = Math.max(right + 6, quotedX);
    else if (quote.verdict === "cheap") marker = Math.min(left - 6, quotedX);
    else marker = quote.band_position === null
      ? Math.max(left, Math.min(right, quotedX))
      : left + (1 - quote.band_position) * (right - left);
  }
  const marks = band ? trades.map((value) => ({ value, caught: value >= Number(band[0]) && value <= Number(band[1]) })) : [];
  const caught = marks.filter((trade) => trade.caught).length;
  const spokenBand = band ? unit === "width" ? format(band[1]) : `${format(band[0])} to ${format(band[1])}`
    : "No interval: not enough comparable trades";
  const description = [
    label, spokenBand, point === undefined ? "" : `Point ${format(point)}`,
    marker === undefined || quotePrice === undefined ? "" : `Quote ${format(quotePrice)}, ${quote?.verdict}`,
    marks.length ? `${caught} caught, ${marks.length - caught} missed` : "",
  ].filter(Boolean).join(". ");
  return <div className={`range-lens range-lens--${size} range-lens--${tone}`}>
    <svg viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none" role="img" aria-label={description}>
      {hasBand && <>
        <line className="range-lens__axis" x1={padding} x2={width - padding} y1={middle} y2={middle} />
        <path key={`${band?.join(":")}:${point}:${opening}`} className={`range-lens__opening${animate ? " range-lens__opening--animate" : ""}`}
          d={opening} style={{ "--lens-origin": `${pupil ?? midpoint}px ${middle}px` } as CSSProperties} />
        {unit !== "width" && [left, right].map((edge, index) => <line key={index}
          className="range-lens__edge" x1={edge} x2={edge} y1={middle - 3} y2={middle + 3} />)}
      </>}
      {pupil !== undefined && <circle className={band ? "range-lens__pupil" : "range-lens__pupil range-lens__pupil--unavailable"}
        cx={pupil} cy={middle} r={size === "hero" ? 4 : 3} />}
      {marks.map(({ value, caught: hit }, index) => <circle key={index} className={`range-lens__trade range-lens__trade--${hit ? "caught" : "missed"}`}
        cx={x(value)} cy={middle} r={2.5} />)}
      {marker !== undefined && <path className={`range-lens__quote range-lens__quote--${quote?.verdict}`}
        d={`M ${marker} ${middle - 8} l 4 4 l -4 4 l -4 -4 Z`}>
        <title>{`Quote ${quotePrice === undefined ? "" : format(quotePrice)}`}</title>
      </path>}
    </svg>
    {band && unit !== "width" && <div className={`range-lens__prices${pricePositions ? " range-lens__prices--positioned" : ""}`} aria-hidden="true">
      {band.map((edge, index) => <code key={index}
        style={pricePositions ? { left: `${pricePositions[index]}%`, transform: `translateX(-${pricePositions[index]}%)` } : undefined}>
        {isRupees ? <><span className="range-lens__rupee">₹</span>{format(edge).slice(1)}</> : format(edge)}</code>)}
    </div>}
    {band && unit === "width" && <div className="range-lens__prices" aria-hidden="true">
      <span>Width</span><code>{format(band[1])}</code>
    </div>}
    {!band && <p className="no-interval">No interval: not enough comparable trades.</p>}
  </div>;
}
