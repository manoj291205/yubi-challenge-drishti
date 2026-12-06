import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { fixture, quoteFixtureNames } from "../api/fixtures";
import type { Schema } from "../api/hooks";
import { QuoteVerdict } from "./QuoteVerdict";
import { PriceHero, PricedLikeBadge } from "./Valuation";

describe("fixture-backed quote verdicts", () => {
  it.each([["AA", "an"], ["A", "an"], ["A+", "an"], ["BBB", "a"]])("uses the spoken article for %s", async (grade, article) => {
    const recorded = await fixture<Schema["QuoteCheck"]>("quote_check_rich");
    const quote: Schema["QuoteCheck"] = { ...recorded, priced_like: {
      actual_grade: grade as NonNullable<Schema["QuoteCheck"]["priced_like"]>["actual_grade"],
      implied_grade: "BB", gap_grades: 2, flag: true,
    } };
    expect(renderToStaticMarkup(<QuoteVerdict quote={quote} />)).toContain(
      `This quote prices ${article} ${grade} bond like BB.`,
    );
  });

  it("labels the rich quote's recorded false priced-like flag independently of the bond badge", async () => {
    const recorded = await fixture<Schema["QuoteCheck"]>("quote_check_rich");
    expect(recorded.priced_like?.flag).toBe(false);
    const html = renderToStaticMarkup(<QuoteVerdict quote={recorded} />);
    expect(html).toContain("Priced in line with its rating");
    expect(html).not.toContain("This quote prices");
  });

  it("shows the same unsigned rich gap in the chip and the verdict sentence", async () => {
    const recorded = await fixture<Schema["QuoteCheck"]>("quote_check_rich");
    const html = renderToStaticMarkup(<QuoteVerdict quote={{ ...recorded, gap_bp: -2.71 }} />);
    expect(html).toContain("<code>3 bp</code>");
    expect(html).toContain("This quote is 3 bp rich");
    expect(html).not.toContain("−3 bp");
  });

  const expectations = [
    ["38 bp rich", "range-lens__quote--rich"],
    ["inside the 90% interval", "range-lens__quote--inside"],
    ["45 bp cheap", "range-lens__quote--cheap"],
    ["Get a second quote", null],
  ] as const;
  it.each(quoteFixtureNames)("renders the recorded verdict from %s", async (name) => {
    const recorded = await fixture<Schema["QuoteCheck"]>(name);
    const [copy, marker] = expectations[quoteFixtureNames.indexOf(name)];
    const valuation = await fixture<Schema["Valuation"]>("valuation_stale_bbb_nbfc");
    const html = renderToStaticMarkup(<>
      <PriceHero {...valuation} reason={valuation.tier_reason} band={recorded.band} quote={recorded} />
      <QuoteVerdict quote={recorded} />
    </>);
    expect(html).toContain(copy);
    if (marker) expect(html).toContain(marker);
    else expect(html).not.toContain("range-lens__quote");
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
