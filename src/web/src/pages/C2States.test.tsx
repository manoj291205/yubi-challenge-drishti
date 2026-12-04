import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../api/client";
import { fixture } from "../api/fixtures";
import type { Schema } from "../api/hooks";
import { Bond } from "./Bond";
import { Home } from "./Home";

const { requests } = vi.hoisted(() => ({ requests: new Map<string, unknown>() }));
vi.mock("../api/hooks", () => ({
  useQuoteCheck: () => ({ mutateAsync: vi.fn() }),
  useFixture: (path: string | null) => requests.get(path?.split("?")[0] ?? "") ?? {
    data: undefined, isPending: true, error: null, refetch: vi.fn(),
  },
}));

beforeEach(() => requests.clear());
const completed = (fixtureValue: unknown) => ({ data: fixtureValue, isPending: false, error: null, refetch: vi.fn() });
const noop = vi.fn();

describe("Home state isolation", () => {
  it("keeps proof loading independent of a failed market query", () => {
    requests.set("/market/overview", { ...completed(undefined), error: new ApiError("market_failed", "Please retry.", 500) });
    const markup = renderToStaticMarkup(<Home asOf="" navigate={noop} startTour={noop} />);
    expect(markup).toContain("Loading coverage");
    expect(markup).toContain("market_failed · Please retry.");
    expect(markup).not.toContain("Traded today");
  });
  it("offers a sample bond instead of showing a blank market grid", async () => {
    const overview = await fixture<Schema["MarketOverview"]>("market_overview");
    requests.set("/market/overview", completed({ ...overview, spread_heatmap: [] }));
    const markup = renderToStaticMarkup(<Home asOf="" navigate={noop} startTour={noop} />);
    expect(markup).toContain("No spreads for this date");
    expect(markup).not.toContain("G-sec curve today");
  });
});

describe("Bond page states", () => {
  const valuationPath = "/bonds/INE9Z3Z07001/valuation";
  const renderBond = () => renderToStaticMarkup(<Bond isin="INE9Z3Z07001" asOf="" openSearch={noop} />);

  it("shows panel skeletons before the valuation arrives", () => {
    expect(renderBond()).toContain("Loading fair price today");
    expect(renderBond()).toContain("Loading why this price");
  });
  it("shows an error with its code and retry action", () => {
    requests.set(valuationPath, { ...completed(undefined), error: new ApiError("valuation_failed", "Please retry.", 500) });
    const markup = renderBond();
    expect(markup).toContain("valuation_failed · Please retry.");
    expect(markup).toContain("Retry");
  });
  it("distinguishes a missing sample from an endpoint error", () => {
    requests.set(valuationPath, { ...completed(undefined), error: new ApiError("not_found", "No recorded valuation.", 404) });
    expect(renderBond()).toContain("Check another bond");
    expect(renderBond()).not.toContain(">Retry");
  });
  it("shows the known estimate without drawing an interval for insufficient data", async () => {
    requests.set(valuationPath, completed(await fixture<Schema["Valuation"]>("valuation_insufficient")));
    const markup = renderBond();
    expect(markup).toContain("No interval: not enough comparable trades.");
    expect(markup).toContain("No range to show yet");
    expect(markup).toContain("Challenge");
    expect(markup).not.toContain("Lower and upper clean-price bounds");
  });
});
