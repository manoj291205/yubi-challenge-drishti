export function price(value: string): string {
  const [whole, fraction = ""] = value.trim().split(".");
  return `${whole || "0"}.${fraction.padEnd(2, "0").slice(0, 2)}`;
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

export function days(value: number | null): string {
  if (value === null) return "never traded";
  if (value === 0) return "today";
  return `${value} days`;
}

export function date(value: string): string {
  return new Intl.DateTimeFormat("en-IN", { day: "2-digit", month: "short", year: "numeric", timeZone: "UTC" }).format(new Date(`${value}T00:00:00Z`));
}
