import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { ConfigPanel } from "./ConfigPanel";
import { QuoteChecker, quoteVerdict } from "./QuoteChecker";

describe("config and quote controls", () => {
  it("uses price direction for quote verdicts", () => {
    expect(quoteVerdict(101, { low: 97, high: 99 })).toBe("rich");
    expect(quoteVerdict(96, { low: 97, high: 99 })).toBe("cheap");
    expect(quoteVerdict(98, { low: 97, high: 99 })).toBe("inside");
    expect(quoteVerdict(98, null)).toBe("no_band");
  });
  it("renders unavailable config controls without pretending to apply", () => {
    const view = renderToStaticMarkup(<ConfigPanel onClose={() => undefined} />);
    expect(view).toContain("95% coverage");
    expect(view).toContain("unavailable");
  });
  it("renders quote input with no-band-safe defaults", () => {
    expect(renderToStaticMarkup(<QuoteChecker />)).toContain("Check quote");
  });
});
