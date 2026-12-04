import { describe, expect, it } from "vitest";
import { fixture } from "../api/fixtures";
import type { Schema } from "../api/hooks";
import { exportPortfolioCsv, parseBatch } from "./batch";

describe("batch parser", () => {
  it("accepts an optional header and normalizes ISINs", () => {
    expect(parseBatch("isin,face_inr\nine000a01000,100000")).toEqual({ holdings: [{ isin: "INE000A01000", face_inr: "100000" }], errors: [] });
  });
  it("reports invalid rows with their source line", () => {
    const result = parseBatch("INE000A01000,0\nshort,100");
    expect(result.holdings).toEqual([]);
    expect(result.errors.map(({ line }) => line)).toEqual([1, 2]);
  });
  it("skips blank lines", () => {
    expect(parseBatch("\nINE000A01000,100\n").holdings).toHaveLength(1);
  });
  it("preserves decimal amounts and rejects extra columns", () => {
    const result = parseBatch("INE000A01000,123456789123456789.01\nINE000A01000,5,6");
    expect(result.holdings[0].face_inr).toBe("123456789123456789.01");
    expect(result.errors[0]).toMatchObject({ line: 2, reason: "Use exactly two columns: ISIN and face value." });
  });
  it("exports exclusions and NAV alongside the holding rows", async () => {
    const portfolio = await fixture<Schema["BatchResponse"]>("batch_response");
    const { items } = await fixture<Schema["BondList"]>("bonds_list");
    const csv = exportPortfolioCsv(portfolio, items);
    expect(csv).toContain('"unknown_isin"');
    expect(csv).toContain('"Northgrid Power Corporation"');
    expect(csv.split("\r\n").at(-1)).toBe('"NAV",,,,"30505305.00","30120887.50","30849225.00",,,');
  });
});
