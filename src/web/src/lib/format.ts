export function price(value: string): string {
  const normalized = value.trim();
  const [whole, fraction = ""] = normalized.replace(/^-/, "").split(".");
  const cents = BigInt(whole || "0") * 100n + BigInt(fraction.padEnd(2, "0").slice(0, 2)) +
    (Number(fraction[2] ?? "0") >= 5 ? 1n : 0n);
  return `${normalized.startsWith("-") && cents > 0n ? "−" : ""}${cents / 100n}.${String(cents % 100n).padStart(2, "0")}`;
}

export function range(low: string, high: string): string {
  return `${price(low)} – ${price(high)}`;
}

export function yieldPct(value: number): string {
  return `${value.toFixed(2)}%`;
}

export function bp(value: number, signed = false): string {
  const rounded = Math.round(value);
  if (!signed) return `${rounded} bp`;
  return `${rounded > 0 ? "+" : rounded < 0 ? "−" : ""}${Math.abs(rounded)} bp`;
}

export function pct(value: number): string {
  return `${(value * 100).toFixed(1)}%`;
}

export function intervalLabel(level: number): string {
  return `${(level * 100).toLocaleString("en-IN", { maximumFractionDigits: 1 })}% interval`;
}

export function days(value: number | null): string {
  if (value === null) return "never traded";
  if (value === 0) return "today";
  return `${value} days`;
}

export function date(value: string): string {
  return new Intl.DateTimeFormat("en-IN", { day: "2-digit", month: "short", year: "numeric", timeZone: "UTC" }).format(new Date(`${value}T00:00:00Z`));
}
