import { describe, expect, it } from "vitest";
import { parseBatch } from "./batch";

describe("batch parser", () => {
  it("accepts an optional header and normalizes ISINs", () => {
    expect(parseBatch("isin,face_inr\nine000a01000,100000")).toEqual({ holdings: [{ isin: "INE000A01000", faceInr: 100000 }], errors: [] });
  });
  it("reports invalid rows with their source line", () => {
    const result = parseBatch("INE000A01000,0\nshort,100");
    expect(result.holdings).toEqual([]);
    expect(result.errors.map(({ line }) => line)).toEqual([1, 2]);
  });
  it("skips blank lines", () => {
    expect(parseBatch("\nINE000A01000,100\n").holdings).toHaveLength(1);
  });
});
