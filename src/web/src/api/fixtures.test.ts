import { describe, expect, it } from "vitest";
import { get } from "./client";
import { fixture } from "./fixtures";
import type { components } from "./types.gen";
import { recordedQuote } from "../pages/Bond";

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
    await expect(recordedQuote(valuation, "yield", request.yield_pct ?? NaN)).resolves.toMatchObject({ verdict: "rich", gap_bp: -38 });
    await expect(recordedQuote(valuation, "yield", 1)).rejects.toThrow("no recorded fixture");
  });

  it("preserves both missing intervals and the no-band quote verdict", async () => {
    const valuation = await fixture<Schema["Valuation"]>("valuation_insufficient");
    expect(valuation.band).toBeNull();
    expect(valuation.fan.every(({ band }) => band === null)).toBe(true);
    await expect(recordedQuote(valuation, "price", 96.25)).resolves.toMatchObject({ verdict: "no_band", band: null });
  });
});
