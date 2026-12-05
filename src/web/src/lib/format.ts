function priceInPaise(value: string): bigint {
  const normalized = value.trim();
  const [whole, fraction = ""] = normalized.replace(/^-/, "").split(".");
  const cents = BigInt(whole || "0") * 100n + BigInt(fraction.padEnd(2, "0").slice(0, 2)) +
    (Number(fraction[2] ?? "0") >= 5 ? 1n : 0n);
  return normalized.startsWith("-") ? -cents : cents;
}

export function offsetPrice(value: string, paise: bigint): string {
  const total = priceInPaise(value) + paise;
  const magnitude = total < 0n ? -total : total;
  return `${total < 0n ? "-" : ""}${magnitude / 100n}.${String(magnitude % 100n).padStart(2, "0")}`;
}

export function price(value: string): string {
  return offsetPrice(value, 0n).replace("-", "−");
}

export function range(low: string, high: string): string {
  return `${price(low)} – ${price(high)}`;
}

export function yieldPct(value: number): string {
  return `${value.toFixed(2)}%`;
}

export function bp(value: number, signed = false): string {
  return `${basisPoints(value, signed)} bp`;
}

export function basisPoints(value: number, signed = false): string {
  const rounded = Math.round(value);
  return `${rounded > 0 && signed ? "+" : rounded < 0 ? "−" : ""}${Math.abs(rounded)}`;
}

export function count(value: number): string {
  return value.toLocaleString("en-IN");
}

export function horizonDays(value: number): string {
  return value === 0 ? "Today" : `+${count(value)} d`;
}

export function seconds(value: number | null): string {
  return value === null ? "—" : `${value.toLocaleString("en-IN", { maximumFractionDigits: 2 })} s`;
}

export function decimal(value: number, maximumFractionDigits = 1, minimumFractionDigits = 0): string {
  return value.toLocaleString("en-IN", { maximumFractionDigits, minimumFractionDigits });
}

export function pValue(value: number): string {
  return `p ${value < 0.001 ? "< 0.001" : `= ${decimal(value, 4)}`}`;
}

export function rupees(value: string, unit: "full" | "crore" = "full"): string {
  if (unit === "crore") {
    const decimalPoint = value.indexOf(".");
    const whole = decimalPoint === -1 ? value : value.slice(0, decimalPoint);
    const scale = 10_000_000n;
    const amount = BigInt(whole);
    const hundredths = (amount * 100n + scale / 2n) / scale;
    return `₹${price(`${hundredths / 100n}.${String(hundredths % 100n).padStart(2, "0")}`)} Cr`;
  }
  const [whole, paise] = price(value).split(".");
  return `₹${BigInt(whole.replace("−", "-")).toLocaleString("en-IN")}${paise === "00" ? "" : `.${paise}`}`;
}

export function pct(value: number): string {
  return `${(value * 100).toFixed(1)}%`;
}

export function rollingCoverageFloor(tracker: number, fixed: number): string {
  if (tracker === fixed) return `The tracker and fixed range had the same rolling coverage floor: ${pct(tracker)}.`;
  const comparison = tracker > fixed ? "higher" : "lower";
  return `The tracker’s rolling coverage floor was ${comparison} than the fixed range’s: ${pct(tracker)} vs ${pct(fixed)}.`;
}

export function percentagePoints(value: number, unit: "short" | "long"): string {
  const amount = decimal(value * 100, 4);
  return `${amount} ${unit === "short" ? "pp" : amount === "1" ? "percentage point" : "percentage points"}`;
}

export function intervalLabel(level: number): string {
  return `${(level * 100).toLocaleString("en-IN", { maximumFractionDigits: 1 })}% interval`;
}

export function days(value: number | null): string {
  if (value === null) return "never traded";
  if (value === 0) return "today";
  return `${count(value)} ${value === 1 ? "day" : "days"}`;
}

export function date(value: string): string {
  return new Intl.DateTimeFormat("en-IN", { day: "2-digit", month: "short", year: "numeric", timeZone: "UTC" }).format(new Date(`${value}T00:00:00Z`));
}

export function shortMonth(value: string): string {
  return new Intl.DateTimeFormat("en-IN", { month: "short", timeZone: "UTC" }).format(new Date(`${value}T00:00:00Z`));
}

export function clockTime(value: string): string {
  return new Intl.DateTimeFormat("en-IN", {
    hour: "2-digit", minute: "2-digit", hourCycle: "h23", timeZone: "Asia/Kolkata",
  }).format(new Date(value));
}

export function autoShare(tiers: Record<string, number>): string {
  const total = Object.values(tiers).reduce((sum, value) => sum + value, 0);
  return total === 0 ? "—" : pct((tiers.auto ?? 0) / total);
}
