import { describe, expect, it } from "vitest";
import { basisPoints, bp, count, date, days, horizonDays, pct, price, range, seconds, yieldPct } from "./format";

describe("display formatting", () => {
  it("keeps decimal display string-safe", () => {
    expect(price("98.1")).toBe("98.10");
    expect(price("94.9370")).toBe("94.94");
    expect(price("99.999")).toBe("100.00");
    expect(range("97.3", "99.20")).toBe("97.30 – 99.20");
  });
  it("formats percentages, basis points and days", () => {
    expect(yieldPct(9)).toBe("9.00%");
    expect(pct(0.905)).toBe("90.5%");
    expect(bp(-38, true)).toBe("−38 bp");
    expect(days(null)).toBe("never traded");
    expect(days(0)).toBe("today");
    expect(days(1)).toBe("1 day");
    expect(basisPoints(-38.1)).toBe("−38");
    expect(basisPoints(21.8, true)).toBe("+22");
    expect(horizonDays(20)).toBe("+20 d");
    expect(count(123456)).toBe("1,23,456");
    expect(seconds(12.345)).toBe("12.35 s");
    expect(seconds(null)).toBe("—");
  });
  it("formats ISO dates in the product locale", () => {
    expect(date("2019-06-28")).toBe("28 Jun 2019");
  });
});
