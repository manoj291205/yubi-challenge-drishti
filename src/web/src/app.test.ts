import { describe, expect, it } from "vitest";
import { pages, titles } from "./App";

describe("Drishti C0 shell", () => {
  it("registers all five product pages", () => {
    expect(pages.map((page) => page.id)).toEqual(["home", "valuation", "calibration", "crisis", "batch"]);
    expect(Object.keys(titles)).toHaveLength(5);
  });

  it("uses the Drishti product copy", () => {
    expect(titles.home.description).toContain("proven error bars");
  });
});
