// @vitest-environment jsdom
import { focusManager, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactElement } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { fixture } from "../api/fixtures";
import type { Schema } from "../api/hooks";
import { TestCard } from "../components/CalibrationKit";
import { Toast } from "../components/Toast";
import { applyConfigMeta, getState, setAlpha, updateMeta } from "../state/store";
import { Batch } from "./Batch";
import { Calibration } from "./Calibration";

vi.mock("../components/chartRuntime", () => ({
  init: () => ({ setOption: vi.fn(), resize: vi.fn(), dispose: vi.fn() }),
}));

function renderPage(page: ReactElement) {
  return render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    {page}
  </QueryClientProvider>);
}

afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  updateMeta({ config_hash: "—" });
  setAlpha(null);
});

describe("Calibration Lab", () => {
  it("loads contract results, sorts by group, toggles unions and previews without applying", async () => {
    const openConfig = vi.fn();
    renderPage(<Calibration openConfig={openConfig} />);
    expect(screen.getByText("Loading promised vs actual")).toBeTruthy();
    await screen.findByText("We promised 90.0%. Real trades landed inside 90.0% of the time.");
    const table = screen.getByRole("table", { name: "Coverage by bond group" });
    expect(within(table).getByRole("columnheader", { name: "Inside" }).getAttribute("aria-sort")).toBe("ascending");
    await userEvent.click(within(table).getByRole("button", { name: "Inside" }));
    expect(within(table).getByRole("columnheader", { name: "Inside" }).getAttribute("aria-sort")).toBe("descending");
    await userEvent.click(screen.getByRole("button", { name: "Unions" }));
    expect(screen.getByRole("button", { name: "Unions" }).getAttribute("aria-pressed")).toBe("true");
    const previousHash = getState().meta.config_hash;
    fireEvent.change(screen.getByRole("slider"), { target: { value: "2" } });
    await screen.findByText("95.1%");
    expect(getState().meta.config_hash).toBe(previousHash);
    await userEvent.click(screen.getByRole("button", { name: "Apply in Live config" }));
    expect(openConfig).toHaveBeenCalledWith(0.05);
  });

  it("shows the structured server error and retries into the empty state", async () => {
    const recorded = await fixture<Schema["CalibrationSummary"]>("calibration_summary");
    const config = await fixture<Schema["ConfigView"]>("config");
    vi.stubEnv("VITE_API_MODE", "live");
    updateMeta(config.meta);
    const backtest = vi.fn()
      .mockImplementationOnce(async () => Response.json({ code: "BACKTEST_ERROR", message: "Backtest unavailable." }, { status: 500 }))
      .mockImplementation(async () => Response.json({ ...recorded, overall: { ...recorded.overall, n: 0 } }));
    const fetchResponse = vi.fn(async (path: string) => path === "/v1/config" ? Response.json(config) : backtest());
    vi.stubGlobal("fetch", fetchResponse);
    renderPage(<Calibration openConfig={() => undefined} />);
    expect(await screen.findAllByText("BACKTEST_ERROR · Backtest unavailable.")).toHaveLength(3);
    await userEvent.click(screen.getAllByRole("button", { name: "Retry" })[0]);
    await screen.findByText("No calibration results");
    expect(fetchResponse).toHaveBeenCalledWith("/v1/calibration/summary", expect.anything());
  });

  it("reports a significant positive DM statistic as a baseline win", async () => {
    const recorded = await fixture<Schema["CalibrationSummary"]>("calibration_summary");
    render(<TestCard test={{ name: "dm_vs_B2", statistic: 3, p_value: 0.01, reject_at_5pct: true }} scores={recorded.scores} />);
    expect(screen.getByText("Fail")).toBeTruthy();
    expect(screen.getByText(/Baseline more accurate/)).toBeTruthy();
    expect(screen.getByText("24.6 vs 29.8 bp")).toBeTruthy();
  });

  it("keeps trailing zeroes when comparing point errors", async () => {
    const recorded = await fixture<Schema["CalibrationSummary"]>("calibration_summary");
    const summary = { ...recorded, scores: recorded.scores.map((score) =>
      score.method === "model" ? { ...score, mae_bp: 28 } : score) };
    vi.stubEnv("VITE_API_MODE", "live");
    const config = await fixture<Schema["ConfigView"]>("config");
    vi.stubGlobal("fetch", vi.fn(async (path: string) => Response.json(path === "/v1/config" ? config : summary)));
    renderPage(<Calibration openConfig={() => undefined} />);
    expect(await screen.findByText("28.0 bp")).toBeTruthy();
    expect(screen.getAllByText(/^28\.0 vs .* bp$/).length).toBeGreaterThan(0);
  });
});

describe("Batch Valuation", () => {
  it("rechecks the config on focus and marks a batch stale after an external change", async () => {
    const response = await fixture<Schema["BatchResponse"]>("batch_response");
    const config = await fixture<Schema["ConfigView"]>("config");
    let currentMeta = response.meta;
    vi.stubEnv("VITE_API_MODE", "live");
    updateMeta(currentMeta);
    const readConfig = vi.fn(async () => Response.json({ ...config, meta: currentMeta }));
    const valueBatch = vi.fn(async () => Response.json({ ...response, meta: currentMeta }));
    vi.stubGlobal("fetch", vi.fn(async (path: string) => {
      if (path === "/v1/config") return readConfig();
      if (path === "/v1/valuations/batch") return valueBatch();
      return Response.json({ items: [], total: 0, meta: response.meta });
    }));
    const client = new QueryClient({ defaultOptions: { queries: { staleTime: Infinity } } });
    render(<QueryClientProvider client={client}><Batch asOf={response.meta.as_of} /></QueryClientProvider>);
    fireEvent.change(screen.getByRole("textbox", { name: "Portfolio holdings CSV" }), {
      target: { value: response.rows.map(({ isin, face_inr }) => `${isin},${face_inr}`).join("\n") },
    });
    await userEvent.click(screen.getByRole("button", { name: "Value 12 bonds" }));
    await screen.findByText(/Your portfolio is worth/);
    await waitFor(() => expect(readConfig).toHaveBeenCalled());

    act(() => focusManager.setFocused(false));
    currentMeta = { ...currentMeta, config_hash: "external-update" };
    expect(screen.queryByText(/This batch result is stale/)).toBeNull();
    act(() => focusManager.setFocused(true));
    try {
      expect(await screen.findByText(/This batch result is stale/)).toBeTruthy();
      expect(screen.getByRole("columnheader", { name: "Previous value range" })).toBeTruthy();
      expect(valueBatch).toHaveBeenCalledOnce();
    } finally {
      focusManager.setFocused(undefined);
    }
  });

  it("flags rows inline and filters them without sending invalid records", async () => {
    renderPage(<Batch asOf="2019-06-28" />);
    const paste = screen.getByRole("textbox", { name: "Portfolio holdings CSV" });
    expect((screen.getByRole("button", { name: "Value 0 bonds" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.change(paste, { target: { value: "isin,face\nINE9Q1A07NN2,2500000\nshort,100\nINE000X00000,0" } });
    const review = screen.getByRole("list", { name: "Rows to fix" });
    expect(within(review).getByText("Line 3")).toBeTruthy();
    expect(within(review).getByText("Line 4")).toBeTruthy();
    const toggle = screen.getByRole("checkbox", { name: "Show only rows to fix" });
    await userEvent.click(toggle);
    expect(within(review).queryByText("Line 2")).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Value 1 valid bond" }));
    expect(await screen.findByText(/no_sample_portfolio ·/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Retry" })).toBeTruthy();
  });

  it("loads and values the recorded sample, reports excluded bonds and starts a new batch", async () => {
    renderPage(<Batch asOf="2019-06-28" />);
    await userEvent.click(screen.getByRole("button", { name: "Load sample portfolio" }));
    await userEvent.click(await screen.findByRole("button", { name: "Value 12 bonds" }));
    await screen.findByText(/Your portfolio is worth/);
    expect(screen.getByText(/range if every bond sat at its band edge/i)).toBeTruthy();
    expect(screen.getByRole("img", { name: /Portfolio value range.*₹3\.01 Cr to ₹3\.08 Cr/ })).toBeTruthy();
    expect(screen.getByText("Unknown ISIN")).toBeTruthy();
    expect(screen.getByText("Excluded: not enough data")).toBeTruthy();
    expect(screen.getByText("Priced like a lower grade")).toBeTruthy();
    expect(await screen.findByRole("rowheader", { name: "Northgrid Power Corporation INE9P2E07OB3" })).toBeTruthy();
    await userEvent.click(screen.getByRole("button", { name: "New batch" }));
    expect((screen.getByRole("button", { name: "Value 0 bonds" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("labels the holding interval at the submitted alpha and makes no NAV coverage promise", async () => {
    const response = await fixture<Schema["BatchResponse"]>("batch_response");
    vi.stubEnv("VITE_API_MODE", "live");
    updateMeta(response.meta);
    const fetchResponse = vi.fn<(path: string, init: RequestInit) => Promise<Response>>(async (path) => {
      const meta = { ...response.meta, config_hash: getState().meta.config_hash };
      return Response.json(path === "/v1/valuations/batch" ? { ...response, meta } : { items: [], total: 0, meta });
    });
    vi.stubGlobal("fetch", fetchResponse);
    setAlpha(0.05);
    renderPage(<Batch asOf={response.meta.as_of} />);
    fireEvent.change(screen.getByRole("textbox", { name: "Portfolio holdings CSV" }), {
      target: { value: response.rows.map(({ isin, face_inr }) => `${isin},${face_inr}`).join("\n") },
    });
    await userEvent.click(screen.getByRole("button", { name: "Value 12 bonds" }));
    expect(await screen.findByRole("columnheader", { name: "95% interval" })).toBeTruthy();
    expect(screen.queryByText(/90%/)).toBeNull();
    expect(screen.getByText(/No coverage promise/)).toBeTruthy();
    act(() => applyConfigMeta({ ...response.meta, config_hash: "restored" }, response.meta.config_hash, 0.1));
    expect(screen.getByText(/This batch result is stale/)).toBeTruthy();
    expect(screen.queryByRole("columnheader", { name: "95% interval" })).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Revalue holdings" }));
    expect(await screen.findByRole("columnheader", { name: "90% interval" })).toBeTruthy();
    const requests = fetchResponse.mock.calls.filter(([path]) => path === "/v1/valuations/batch");
    expect(requests.map(([, init]) => JSON.parse(String(init.body)).alpha)).toEqual([0.05, 0.1]);
    expect(screen.queryByText(/This batch result is stale/)).toBeNull();
    act(() => applyConfigMeta(response.meta, "", null));
  });
});

it("announces the toast and lets a keyboard user dismiss it", async () => {
  const dismiss = vi.fn();
  render(<Toast message="CSV exported." dismiss={dismiss} />);
  expect(screen.getByRole("status").textContent).toBe("CSV exported.");
  await userEvent.tab();
  await userEvent.keyboard("{Enter}");
  expect(dismiss).toHaveBeenCalledOnce();
});
