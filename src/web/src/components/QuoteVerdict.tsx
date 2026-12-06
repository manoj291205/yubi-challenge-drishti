import type { components } from "../api/types.gen";
import { bp, intervalLabel } from "../lib/format";

type QuoteCheck = components["schemas"]["QuoteCheck"];
const labels = { rich: "↑ Rich", cheap: "↓ Cheap", inside: "✓ Inside", no_band: "— No band" };

export function QuoteVerdict({ quote }: { quote: QuoteCheck }) {
  const { verdict, band, gap_bp, priced_like } = quote;
  const interval = band ? intervalLabel(band.level) : "interval";
  const gap = gap_bp === null ? "" : bp(Math.abs(gap_bp));
  const messages = {
    rich: `This quote is ${gap} rich: you would overpay.`,
    cheap: `This quote is ${gap} cheap versus the ${interval}.`,
    inside: `This quote is inside the ${interval}.`,
    no_band: "Not enough comparable trades to judge this quote. Get a second quote.",
  };
  const article = priced_like && /^A{1,2}[+-]?$/.test(priced_like.actual_grade) ? "an" : "a";

  return <div role="status">
    <p className={`quote-result quote-result--${verdict}`}>
      <strong>{labels[verdict]}</strong>{gap_bp !== null && <> · <code>{verdict === "rich" ? gap : bp(gap_bp, true)}</code></>}
    </p>
    <p>{messages[verdict]}</p>
    {priced_like?.flag === false && <p>Priced in line with its rating</p>}
    {priced_like?.flag && priced_like.actual_grade !== priced_like.implied_grade && <p>
      This quote prices {article} {priced_like.actual_grade} bond like {priced_like.implied_grade}.
    </p>}
  </div>;
}
