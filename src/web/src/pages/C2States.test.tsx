// @vitest-environment jsdom
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../api/client";
import { fixture } from "../api/fixtures";
import type { Schema } from "../api/hooks";
import { Bond } from "./Bond";
import { Home } from "./Home";
import { act } from "@testing-library/react";
import { setAlpha } from "../state/store";

const { requests, queryPaths, checkQuote, setOption } = vi.hoisted(() => ({
  requests: new Map<string, unknown>(), queryPaths: [] as (string | null)[], checkQuote: vi.fn(), setOption: vi.fn(),
}));
vi.mock("../components/chartRuntime", () => ({ init: () => ({ setOption, resize: vi.fn(), dispose: vi.fn() }) }));
vi.mock("../api/hooks", () => ({
  useBondCatalog: () => ({ data: undefined, isPending: true, error: null, refetch: vi.fn() }),
  useQuoteCheck: () => ({ mutateAsync: checkQuote }),
  useQuoteExamples: () => ({ data: [] }),
  useFixture: (path: string | null) => {
    queryPaths.push(path);
    return requests.get(path?.split("?")[0] ?? "") ?? {
      data: undefined, isPending: true, error: null, refetch: vi.fn(),
    };
  },
}));

beforeEach(() => { requests.clear(); queryPaths.length = 0; checkQuote.mockReset(); setOption.mockClear(); setAlpha(null); });
afterEach(() => { cleanup(); vi.unstubAllEnvs(); });
const completed = (fixtureValue: unknown) => ({ data: fixtureValue, isPending: false, error: null, refetch: vi.fn() });
const noop = vi.fn();

describe("Home state isolation", () => {
  it("shows an empty crisis tile only for a not_found 404", () => {
    const home = () => <Home asOf="2019-06-28" navigate={noop} startTour={noop} />;
    requests.set("/crisis/replay", { ...completed(undefined), error: new ApiError("not_found", "No replay.", 404) });
    const { rerender } = render(home());
    const tile = within(screen.getByRole("heading", { name: "Crisis recovery" }).closest("article")!);
    expect(tile.getByText("No shock in this data.").parentElement?.textContent).toBe(
      "No shock in this data. The replay needs a shock date inside the backtest; set scenarios.ilfs.start_date to a date in your data.",
    );
    expect(tile.queryByRole("alert")).toBeNull();
    expect(tile.queryByRole("button", { name: "Retry" })).toBeNull();

    for (const error of [
      new ApiError("not_found", "Replay service failed.", 500),
      new ApiError("unknown_route", "Unexpected route.", 404),
      new TypeError("Network request failed."),
    ]) {
      requests.set("/crisis/replay", { ...completed(undefined), error });
      rerender(home());
      expect(tile.getByRole("alert").textContent).toContain(error.message);
      expect(tile.getByRole("button", { name: "Retry" })).toBeTruthy();
    }
  });

  it("lays out hero, confidence metrics, method and market as consecutive sections", () => {
    render(<Home asOf="2019-06-28" navigate={noop} startTour={noop} />);
    const sections = [
      screen.getByRole("heading", { level: 1 }),
      screen.getByRole("heading", { name: "Confidence metrics, proven by backtest" }),
      screen.getByRole("heading", { name: "How it works" }),
      screen.getByRole("heading", { name: "Market today" }),
    ].map((heading) => heading.closest("section"));
    expect(Array.from(sections[0]?.parentElement?.children ?? [])).toEqual(sections);
  });
  it("keeps proof loading independent and retries only the failed market query", async () => {
    const retryMarket = vi.fn();
    requests.set("/market/overview", { ...completed(undefined), refetch: retryMarket, error: new ApiError("market_failed", "Please retry.", 500) });
    render(<Home asOf="2019-06-28" navigate={noop} startTour={noop} />);
    expect(screen.getByText("Loading coverage")).toBeTruthy();
    expect(screen.getByText("market_failed · Please retry.")).toBeTruthy();
    expect(screen.queryByText("Traded today")).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(retryMarket).toHaveBeenCalledOnce();
  });
  it("offers a sample bond instead of showing a blank market grid", async () => {
    const overview = await fixture<Schema["MarketOverview"]>("market_overview");
    requests.set("/market/overview", completed({ ...overview, spread_heatmap: [] }));
    const navigate = vi.fn();
    render(<Home asOf="2019-06-28" navigate={navigate} startTour={noop} />);
    expect(screen.getByText("No spreads for this date")).toBeTruthy();
    expect(screen.queryByRole("img", { name: /G-sec curve today/ })).toBeNull();
    const sampleActions = screen.getAllByRole("button", { name: "Open a sample bond" });
    await userEvent.click(sampleActions.at(-1)!);
    expect(navigate).toHaveBeenCalledWith(`/bond/${overview.top_movers[0]?.isin}`);
  });
});

describe("Bond page states", () => {
  const valuationPath = "/bonds/INE9Z3Z07001/valuation";
  const renderBond = (openSearch = noop) => render(<Bond isin="INE9Z3Z07001" asOf="2019-06-28" openSearch={openSearch} />);

  it("checks a price just above the live upper band edge in the tour", async () => {
    vi.stubEnv("VITE_API_MODE", "live");
    const valuation = await fixture<Schema["Valuation"]>("valuation_stale_bbb_nbfc");
    requests.set(valuationPath, completed({ ...valuation, band: { ...valuation.band!, clean_price: ["94.81", "99.42"] } }));
    checkQuote.mockResolvedValue(await fixture<Schema["QuoteCheck"]>("quote_check_rich"));
    render(<Bond isin="INE9Z3Z07001" asOf="2019-06-28" openSearch={noop} demoQuote />);
    await userEvent.click(screen.getByRole("button", { name: "Check a rich quote" }));
    expect(checkQuote).toHaveBeenCalledWith(expect.objectContaining({ clean_price: "99.52" }));
    expect(await screen.findByText(/38 bp rich/)).toBeTruthy();
    const hero = screen.getByRole("heading", { name: "Fair price today" }).closest("section")!;
    expect(within(hero).getByRole("img", { name: /Quote .*rich/ }).querySelector(".range-lens__quote--rich")).toBeTruthy();
    expect(screen.getAllByRole("img", { name: /Quote .*rich/ })).toHaveLength(1);
  });

  it("submits a large guided quote as an exact, ungrouped decimal", async () => {
    vi.stubEnv("VITE_API_MODE", "live");
    const valuation = await fixture<Schema["Valuation"]>("valuation_stale_bbb_nbfc");
    requests.set(valuationPath, completed({
      ...valuation,
      point: { ...valuation.point, clean_price: "123456789123456789.41" },
      band: { ...valuation.band!, clean_price: ["94.81", "123456789123456789.42"] },
    }));
    checkQuote.mockResolvedValue(await fixture<Schema["QuoteCheck"]>("quote_check_rich"));
    render(<Bond isin="INE9Z3Z07001" asOf="2019-06-28" openSearch={noop} demoQuote />);
    expect(screen.getByText("123456789123456789.41")).toBeTruthy();
    await userEvent.click(screen.getByRole("button", { name: "Check a rich quote" }));
    expect(await screen.findByText(/38 bp rich/)).toBeTruthy();
    const expected = expect.objectContaining({ clean_price: "123456789123456789.52" });
    expect(checkQuote).toHaveBeenNthCalledWith(1, expected);
    await userEvent.click(screen.getByRole("button", { name: "Check" }));
    expect(checkQuote).toHaveBeenNthCalledWith(2, expected);
  });

  it("identifies a missing forecast band without hiding the other horizons", async () => {
    const valuation = await fixture<Schema["Valuation"]>("valuation_stale_bbb_nbfc");
    const fan = valuation.fan.map((horizon) => horizon.horizon_days === 20 ? { ...horizon, band: null } : horizon);
    requests.set(valuationPath, completed({ ...valuation, fan }));
    renderBond();
    expect(screen.getByText("+20 d: no band")).toBeTruthy();
    const horizons = within(screen.getByRole("group", { name: "Lower and upper clean-price bounds by horizon" }));
    const lenses = horizons.getAllByRole("img", { name: /clean-price bounds/i });
    expect(lenses).toHaveLength(4);
    expect(lenses.map((lens) => Boolean(lens.querySelector(".range-lens__opening")))).toEqual([true, true, false, true]);
    expect(horizons.getByRole("img", { name: /\+20 d.*No interval/ }).querySelector(".range-lens__pupil--unavailable")).toBeTruthy();
  });

  it("requests a new valuation when config changes the miss rate", () => {
    renderBond();
    act(() => setAlpha(0.05));
    expect(queryPaths).toContain(`${valuationPath}?date=2019-06-28&alpha=0.05`);
  });

  it("shows panel skeletons before the valuation arrives", () => {
    renderBond();
    expect(screen.getByText("Loading fair price today")).toBeTruthy();
    expect(screen.getByText("Loading why this price")).toBeTruthy();
  });
  it("shows one error and retries the single request shared by the valuation panels", async () => {
    const retry = vi.fn();
    requests.set(valuationPath, { ...completed(undefined), refetch: retry, error: new ApiError("valuation_failed", "Please retry.", 500) });
    renderBond();
    expect(screen.getByRole("alert").textContent).toContain("valuation_failed · Please retry.");
    expect(screen.getByText("Could not price this bond")).toBeTruthy();
    await userEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(retry).toHaveBeenCalledOnce();
  });
  it("opens search for a missing sample instead of prompting a retry", async () => {
    requests.set(valuationPath, { ...completed(undefined), error: new ApiError("not_found", "No recorded valuation.", 404) });
    const openSearch = vi.fn();
    renderBond(openSearch);
    expect(screen.queryByRole("button", { name: "Retry" })).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Check another bond" }));
    expect(openSearch).toHaveBeenCalledOnce();
  });
  it("shows the known estimate without drawing an interval for insufficient data", async () => {
    requests.set(valuationPath, completed(await fixture<Schema["Valuation"]>("valuation_insufficient")));
    renderBond();
    expect(screen.getByText("No interval: not enough comparable trades.")).toBeTruthy();
    expect(screen.getByText("No range to show yet")).toBeTruthy();
    expect(screen.getByText("Challenge")).toBeTruthy();
    expect(screen.queryByRole("group", { name: /clean-price bounds/ })).toBeNull();
  });
});
