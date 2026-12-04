import { describe, expect, it } from "vitest";
import { get } from "./client";
import { fixture, recordedQuote } from "./fixtures";
import type { components } from "./types.gen";

type Schema = components["schemas"];

describe("frozen C2 fixtures", () => {
  it("filters the bond universe by sector and rating bucket", async () => {
    const { items } = await get<Schema["BondList"]>("/bonds?sector=NBFC&rating=BBB%2B+and+below");
    expect(items.map(({ isin }) => isin)).toContain("INE9Q1A07NN2");
    expect(items.every(({ sector, rating }) => sector === "NBFC" && !/^(AAA|AA|A[+-]?$)/.test(rating))).toBe(true);
  });

  it("does not reuse the featured bond history for another ISIN", async () => {
    await expect(get("/bonds/INE9Z3Z07001/history")).rejects.toMatchObject({ status: 404 });
    await expect(get("/bonds/INE9Q1A07NN2/history")).resolves.toMatchObject({ isin: "INE9Q1A07NN2" });
  });

  it("reports the recorded rich quote and rejects unsupported inputs", async () => {
    const valuation = await fixture<Schema["Valuation"]>("valuation_stale_bbb_nbfc");
    const request = await fixture<Schema["QuoteCheckIn"]>("quote_check_in");
    await expect(recordedQuote(valuation.bond.isin, "yield", request.yield_pct ?? NaN)).resolves.toMatchObject({ verdict: "rich", gap_bp: -38 });
    await expect(recordedQuote(valuation.bond.isin, "yield", 1)).rejects.toThrow("no recorded fixture");
  });

  it("uses the recorded clean-price and yield examples for inside and cheap", async () => {
    await expect(recordedQuote("INE9Q1A07NN2", "price", 94.2151)).resolves.toMatchObject({ verdict: "inside", gap_bp: 0, band_position: 0.566 });
    await expect(recordedQuote("INE9Q1A07NN2", "yield", 14.7)).resolves.toMatchObject({ verdict: "cheap", gap_bp: 45 });
  });

  it("preserves both missing intervals and the no-band quote verdict", async () => {
    const valuation = await fixture<Schema["Valuation"]>("valuation_insufficient");
    expect(valuation.band).toBeNull();
    expect(valuation.fan.every(({ band }) => band === null)).toBe(true);
    await expect(recordedQuote(valuation.bond.isin, "price", 96.25)).resolves.toMatchObject({ verdict: "no_band", band: null });
  });
});
