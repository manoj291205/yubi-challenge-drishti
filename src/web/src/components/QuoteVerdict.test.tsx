import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { fixture, quoteFixtureNames } from "../api/fixtures";
import type { Schema } from "../api/hooks";
import { QuoteVerdict } from "./QuoteVerdict";
import { PricedLikeBadge } from "./Valuation";

describe("fixture-backed quote verdicts", () => {
  it("labels the rich quote's recorded false priced-like flag independently of the bond badge", async () => {
    const recorded = await fixture<Schema["QuoteCheck"]>("quote_check_rich");
    expect(recorded.priced_like?.flag).toBe(false);
    const html = renderToStaticMarkup(<QuoteVerdict quote={recorded} />);
    expect(html).toContain("Quote priced-like flag: none.");
    expect(html).not.toContain("This quote prices");
  });

  const expectations = [
    ["38 bp rich", "interval-strip__marker--right"],
    ["inside the 90% interval", "interval-strip__marker--inside"],
    ["45 bp cheap", "interval-strip__marker--left"],
    ["Get a second quote", null],
  ] as const;
  it.each(quoteFixtureNames)("renders the recorded verdict from %s", async (name) => {
    const recorded = await fixture<Schema["QuoteCheck"]>(name);
    const [copy, marker] = expectations[quoteFixtureNames.indexOf(name)];
    const html = renderToStaticMarkup(<QuoteVerdict quote={recorded} />);
    expect(html).toContain(copy);
    if (marker) expect(html).toContain(marker);
    else expect(html).not.toContain("interval-strip__marker");
    if (recorded.verdict === "inside") expect(html).toContain("left:47.228%");
  });
});

describe("priced-like indicator", () => {
  it.each([
    ["valuation_stale_bbb_nbfc", "Priced like BB"],
    ["valuation_liquid_aaa", ""],
    ["valuation_insufficient", "Priced like: n/a"],
  ])("renders the classification from %s", async (name, label) => {
    const { priced_like } = await fixture<Schema["Valuation"]>(name);
    const html = renderToStaticMarkup(<PricedLikeBadge pricedLike={priced_like && {
      actualGrade: priced_like.actual_grade, impliedGrade: priced_like.implied_grade,
      flag: priced_like.flag, gapGrades: priced_like.gap_grades,
    }} />);
    if (label) expect(html).toContain(label);
    else expect(html).toBe("");
    if (priced_like?.flag) expect(html).toContain("tabindex=\"0\"");
  });
});
