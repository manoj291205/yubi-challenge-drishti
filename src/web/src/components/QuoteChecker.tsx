import { useState } from "react";
import { Button } from "./Button";

export type QuoteVerdict = "inside" | "rich" | "cheap" | "no_band";
export function quoteVerdict(quote: number, band: { low: number; high: number } | null): QuoteVerdict {
  if (!band) return "no_band";
  if (quote > band.high) return "rich";
  if (quote < band.low) return "cheap";
  return "inside";
}

function message(verdict: QuoteVerdict, gap: number): string {
  if (verdict === "no_band") return "Not enough comparable trades to judge this quote.";
  if (verdict === "rich") return `This quote is ${Math.abs(gap)} bp rich: you would overpay.`;
  if (verdict === "cheap") return `This quote is ${Math.abs(gap)} bp cheap versus the interval.`;
  return "This quote is inside the interval.";
}

export function QuoteChecker({ band = null }: { band?: { low: number; high: number } | null }) {
  const [mode, setMode] = useState<"price" | "yield">("price");
  const [value, setValue] = useState("");
  const [result, setResult] = useState<{ verdict: QuoteVerdict; gap: number } | null>(null);
  function submit() {
    const quote = Number(value);
    if (!Number.isFinite(quote)) { setResult(null); return; }
    const verdict = mode === "price" ? quoteVerdict(quote, band) : "no_band";
    const gap = band ? quote - band.high : 0;
    setResult({ verdict, gap });
  }
  return <section className="quote-checker" data-tour="quote-checker"><h3>Quote checker</h3><div className="quote-mode" role="group" aria-label="Quote type"><Button variant={mode === "price" ? "primary" : "outline"} onClick={() => setMode("price")}>Price</Button><Button variant={mode === "yield" ? "primary" : "outline"} onClick={() => setMode("yield")}>Yield</Button></div><label>Quoted {mode}<input inputMode="decimal" value={value} onChange={(event) => setValue(event.target.value)} /></label><Button onClick={submit}>Check quote</Button>{result && <p role="status" className={`quote-result quote-result--${result.verdict}`}>{message(result.verdict, result.gap)}</p>}</section>;
}
