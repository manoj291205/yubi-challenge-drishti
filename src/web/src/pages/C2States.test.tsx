// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../api/client";
import { fixture } from "../api/fixtures";
import type { Schema } from "../api/hooks";
import { Bond } from "./Bond";
import { Home } from "./Home";
import { act } from "@testing-library/react";
import { setAlpha } from "../state/store";

const { requests, queryPaths } = vi.hoisted(() => ({ requests: new Map<string, unknown>(), queryPaths: [] as (string | null)[] }));
vi.mock("../api/hooks", () => ({
  useBondCatalog: () => ({ data: undefined, isPending: true, error: null, refetch: vi.fn() }),
  useQuoteCheck: () => ({ mutateAsync: vi.fn() }),
  useQuoteExamples: () => ({ data: [] }),
  useFixture: (path: string | null) => {
    queryPaths.push(path);
    return requests.get(path?.split("?")[0] ?? "") ?? {
      data: undefined, isPending: true, error: null, refetch: vi.fn(),
    };
  },
}));

beforeEach(() => { requests.clear(); queryPaths.length = 0; setAlpha(null); });
afterEach(cleanup);
const completed = (fixtureValue: unknown) => ({ data: fixtureValue, isPending: false, error: null, refetch: vi.fn() });
const noop = vi.fn();

describe("Home state isolation", () => {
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
    expect(screen.queryByRole("img", { name: /clean-price bounds/ })).toBeNull();
  });
});
