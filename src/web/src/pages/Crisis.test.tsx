// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fixture } from "../api/fixtures";
import type { Schema } from "../api/hooks";
import { GuidedTour } from "../shell/GuidedTour";
import { updateMeta } from "../state/store";
import { Crisis } from "./Crisis";

const { reduceMotion, chartInit, setOption } = vi.hoisted(() => {
  const setOption = vi.fn();
  return {
    reduceMotion: vi.fn(() => false),
    chartInit: vi.fn(() => ({ setOption, resize: vi.fn(), dispose: vi.fn() })),
    setOption,
  };
});
vi.mock("motion/react", async (importOriginal) => ({
  ...await importOriginal<typeof import("motion/react")>(),
  useReducedMotion: reduceMotion,
}));
vi.mock("../components/chartRuntime", () => ({ init: chartInit }));

beforeEach(() => {
  vi.stubGlobal("ResizeObserver", class {
    observe() {}
    disconnect() {}
  });
  chartInit.mockClear();
  setOption.mockClear();
});

function renderCrisis() {
  render(<QueryClientProvider client={new QueryClient()}><Crisis /></QueryClientProvider>);
}

async function configWithTolerance(meta: Schema["Meta"], tolerance: number) {
  const config = await fixture<Schema["ConfigView"]>("config");
  const field: Schema["ConfigField"] = {
    key: "crisis.recovery_tol", type: "number", reload: "warm", value: tolerance, description: "Recovery tolerance",
  };
  return { ...config, meta, fields: [...config.fields, field] };
}

afterEach(() => {
  cleanup();
  updateMeta({ config_hash: "—" });
  reduceMotion.mockReturnValue(false);
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe("Crisis Replay", () => {
  it("shows a neutral empty state when the live replay returns a not_found 404", async () => {
    const config = await fixture<Schema["ConfigView"]>("config");
    updateMeta(config.meta);
    vi.stubEnv("VITE_API_MODE", "live");
    vi.stubGlobal("fetch", vi.fn(async (path: string) => path === "/v1/config"
      ? Response.json(config)
      : Response.json({ code: "not_found", message: "The backtest does not span the shock scenario." }, { status: 404 })));
    renderCrisis();
    expect(await screen.findByRole("heading", { name: "No shock in this data." })).toBeTruthy();
    expect(screen.getByText("The replay needs a shock date inside the backtest; set scenarios.ilfs.start_date to a date in your data.")).toBeTruthy();
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.queryByRole("button", { name: "Retry" })).toBeNull();
  });

  it("separates coverage recovery from the tracker quantile adaptation count", async () => {
    reduceMotion.mockReturnValue(true);
    renderCrisis();
    const caption = await screen.findByRole("status");
    expect(caption.textContent).toBe("Drishti returned to within 2 pp of target on 22 Oct 2018.");
    const stats = screen.getByRole("complementary", { name: "Replay statistics" });
    const adaptation = within(stats).getByRole("group", { name: "Tracker quantile adaptation" });
    expect(within(adaptation).getByText("21 trades")).toBeTruthy();
    const phases = screen.getByLabelText("Replay phases");
    expect(within(phases).getByText("The tracker’s rolling coverage floor was higher than the fixed range’s: 83.1% vs 65.2%.")).toBeTruthy();
    expect(within(phases).getByText("The tracker quantile took 21 trades to reach the post-shock level.")).toBeTruthy();
  });

  it("uses the live recovery tolerance in the coverage-race tour step", async () => {
    const replay = await fixture<Schema["CrisisReplay"]>("crisis_replay");
    const config = await configWithTolerance(replay.meta, 0.03);
    vi.stubEnv("VITE_API_MODE", "live");
    vi.stubGlobal("fetch", vi.fn(async (path: string) => Response.json(path === "/v1/config" ? config : replay)));
    vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue(new DOMRect(20, 100, 600, 400));
    reduceMotion.mockReturnValue(true);
    render(<QueryClientProvider client={new QueryClient()}>
      <Crisis demo="crisis-race" />
      <GuidedTour index={6} next={vi.fn()} back={vi.fn()} exit={vi.fn()} />
    </QueryClientProvider>);
    expect(await screen.findByText(/Recovery means rolling coverage gets back to within 3 percentage points of the target/)).toBeTruthy();
  });

  it("states that the tracker stayed within the configured tolerance in its KPI", async () => {
    const recorded = await fixture<Schema["CrisisReplay"]>("crisis_replay");
    const config = await configWithTolerance(recorded.meta, 0.03);
    const replay = {
      ...recorded, target: 0.95, shock_date: recorded.series[0].date,
      series: recorded.series.slice(0, 2).map((point) => ({ ...point, tracker_coverage: 0.925 })),
    };
    vi.stubEnv("VITE_API_MODE", "live");
    vi.stubGlobal("fetch", vi.fn(async (path: string) => Response.json(path === "/v1/config" ? config : replay)));
    reduceMotion.mockReturnValue(true);
    renderCrisis();
    const stats = await screen.findByRole("complementary", { name: "Replay statistics" });
    const tracker = within(stats).getByRole("heading", { name: "Drishti" }).parentElement!;
    expect(await within(tracker).findByText("Stayed within 3 pp of target")).toBeTruthy();
  });

  it.each([
    { finalCoverage: 0.94, currentNote: null },
    { finalCoverage: 0.88, currentNote: "Rolling coverage is now 88.0%, below the 93.0% recovery threshold." },
  ])("dates the return to target and reflects current coverage at the end ($finalCoverage)", async ({ finalCoverage, currentNote }) => {
    const recorded = await fixture<Schema["CrisisReplay"]>("crisis_replay");
    const config = await configWithTolerance(recorded.meta, 0.02);
    const series = recorded.series.slice(0, 3).map((point, index) => ({
      ...point, tracker_coverage: [0.89, 0.93, finalCoverage][index], split_coverage: 0.95,
    }));
    const replay = { ...recorded, target: 0.95, shock_date: series[0].date, series };
    vi.stubEnv("VITE_API_MODE", "live");
    vi.stubGlobal("fetch", vi.fn(async (path: string) => Response.json(path === "/v1/config" ? config : replay)));
    reduceMotion.mockReturnValue(true);
    renderCrisis();
    const headline = "Drishti returned to within 2 pp of target on 17 Jul 2018.";
    expect(await screen.findByRole("heading", { name: headline })).toBeTruthy();
    if (currentNote) expect(screen.getByText(currentNote)).toBeTruthy();
    else expect(screen.queryByText(/below the .* recovery threshold/)).toBeNull();
    expect(screen.getByRole("status").textContent).toContain(headline);
  });

  it("displays both range widths in separate labels even when their values coincide", async () => {
    const recorded = await fixture<Schema["CrisisReplay"]>("crisis_replay");
    const replay = {
      ...recorded,
      series: recorded.series.slice(0, 1).map((point) => ({ ...point, tracker_width_bp: 137, split_width_bp: 137 })),
    };
    const config = await configWithTolerance(replay.meta, 0.02);
    updateMeta(replay.meta);
    vi.stubEnv("VITE_API_MODE", "live");
    vi.stubGlobal("fetch", vi.fn(async (path: string) => Response.json(path === "/v1/config" ? config : replay)));
    renderCrisis();
    const legend = await screen.findByRole("group", { name: "Range width" });
    expect(within(legend).getByText("Drishti")).toBeTruthy();
    expect(within(legend).getByText("Fixed range")).toBeTruthy();
    expect(within(legend).getAllByText("137 bp")).toHaveLength(2);
    await waitFor(() => expect(setOption).toHaveBeenCalledWith(expect.objectContaining({
      series: expect.arrayContaining([
        expect.objectContaining({ id: "tracker_width_bp", endLabel: expect.objectContaining({ show: false }) }),
        expect.objectContaining({ id: "split_width_bp", endLabel: expect.objectContaining({ show: false }) }),
      ]),
    }), expect.anything()));
  });

  it("loads the frozen replay, seeks to the shock and exposes the recorded recovery counts", async () => {
    const replay = await fixture<Schema["CrisisReplay"]>("crisis_replay");
    renderCrisis();
    expect(screen.getByText("Loading share of recent trades inside the range")).toBeTruthy();
    await screen.findByText("Before the shock, coverage tracks the target.");
    await userEvent.click(screen.getByRole("button", { name: "Jump to shock" }));
    await screen.findByText("The shock hits. Fixed-range coverage drops.");
    expect(screen.getByRole("button", { name: "Pause" })).toBeTruthy();
    await userEvent.click(screen.getByRole("button", { name: "2×" }));
    expect(screen.getByRole("button", { name: "2×" }).getAttribute("aria-pressed")).toBe("true");
    const slider = screen.getByRole("slider", { name: "Replay position" });
    fireEvent.change(slider, { target: { value: String(replay.series.length - 1) } });
    expect(screen.getByRole("button", { name: "Play" })).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Drishti returned to within 2 pp of target on 22 Oct 2018." })).toBeTruthy();
    const stats = screen.getByRole("complementary", { name: "Replay statistics" });
    expect(within(stats).queryByText("Trades since shock")).toBeNull();
    expect(within(stats).getByText("21 trades")).toBeTruthy();
    expect(within(stats).getByText("≈ 21.6 trades")).toBeTruthy();
    expect(within(stats).getByText("110 trades")).toBeTruthy();
    expect(chartInit).toHaveBeenCalledOnce();
    expect(setOption.mock.calls.length).toBeGreaterThan(1);
    expect(setOption.mock.calls.every(([option]) => option.animation === false)).toBe(true);
  });

  it("offers a static chart and scrubber when reduced motion is enabled", async () => {
    reduceMotion.mockReturnValue(true);
    renderCrisis();
    await screen.findByRole("heading", { name: "Drishti returned to within 2 pp of target on 22 Oct 2018." });
    expect(screen.queryByRole("button", { name: "Play" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Jump to shock" })).toBeNull();
    fireEvent.change(screen.getByRole("slider"), { target: { value: "0" } });
    expect(screen.getByText("Before the shock, coverage tracks the target.")).toBeTruthy();
  });

  it("finishes the tour replay with the recorded recovery counts and playback paused", async () => {
    const queryClient = new QueryClient();
    const tree = (demo: string) => <QueryClientProvider client={queryClient}><Crisis demo={demo} /></QueryClientProvider>;
    const { rerender } = render(tree("crisis-race"));
    await screen.findByRole("button", { name: "Pause" });
    rerender(tree("recovery"));
    expect(screen.getByRole("heading", { name: "Drishti returned to within 2 pp of target on 22 Oct 2018." })).toBeTruthy();
    const scrubber = screen.getByRole<HTMLInputElement>("slider");
    expect(scrubber.value).toBe(scrubber.max);
    expect(screen.getByRole("button", { name: "Play" })).toBeTruthy();
    const stats = screen.getByRole("complementary", { name: "Replay statistics" });
    expect(within(stats).getByText("21 trades")).toBeTruthy();
    expect(within(stats).getByText("≈ 21.6 trades")).toBeTruthy();
    expect(within(stats).getByText("110 trades")).toBeTruthy();
  });

  it("reveals observed recovery at the two-point floor before the full target is reached", async () => {
    const recorded = await fixture<Schema["CrisisReplay"]>("crisis_replay");
    const replay = {
      ...recorded, target: 0.95, shock_date: recorded.series[0].date,
      series: recorded.series.slice(0, 4).map((point, index) => ({
        ...point, tracker_coverage: [0.94, 0.92, 0.93, 0.95][index], split_coverage: 0.95,
      })),
    };
    const config = await configWithTolerance(replay.meta, 0.02);
    vi.stubEnv("VITE_API_MODE", "live");
    vi.stubGlobal("fetch", vi.fn(async (path: string) => Response.json(path === "/v1/config" ? config : replay)));
    renderCrisis();
    await screen.findByRole("heading", { name: "Within 2 pp of 95.0% after" });
    const scrubber = screen.getByRole("slider");
    fireEvent.change(scrubber, { target: { value: "1" } });
    expect(screen.queryByText("21 trades")).toBeNull();
    fireEvent.change(scrubber, { target: { value: "2" } });
    expect(screen.getByRole("heading", { name: "Drishti returned to within 2 pp of target on 18 Jul 2018." })).toBeTruthy();
    expect(screen.getByText("21 trades")).toBeTruthy();
  });

  it("uses the configured three-point floor for both recovery timing and copy", async () => {
    const recorded = await fixture<Schema["CrisisReplay"]>("crisis_replay");
    const replay = {
      ...recorded, target: 0.95, shock_date: recorded.series[0].date,
      series: recorded.series.slice(0, 4).map((point, index) => ({
        ...point, tracker_coverage: [0.94, 0.91, 0.92, 0.95][index], split_coverage: 0.95,
      })),
    };
    const config = await configWithTolerance(replay.meta, 0.03);
    vi.stubEnv("VITE_API_MODE", "live");
    const fetchConfig = vi.fn(async () => Response.json(config));
    vi.stubGlobal("fetch", vi.fn(async (path: string) =>
      path === "/v1/config" ? fetchConfig() : Response.json(replay)));
    renderCrisis();
    expect(await screen.findByRole("heading", { name: "Within 3 pp of 95.0% after" })).toBeTruthy();
    expect(fetchConfig).toHaveBeenCalled();
    const scrubber = screen.getByRole("slider");
    fireEvent.change(scrubber, { target: { value: "1" } });
    expect(screen.queryByText("21 trades")).toBeNull();
    fireEvent.change(scrubber, { target: { value: "2" } });
    expect(screen.getByRole("heading", { name: "Drishti returned to within 3 pp of target on 18 Jul 2018." })).toBeTruthy();
    expect(screen.getByText("21 trades")).toBeTruthy();
  });

  it.each([
    { fixedMinimum: 0.7, trackerMinimum: 0.65, caption: "The tracker’s rolling coverage floor was lower than the fixed range’s: 65.0% vs 70.0%." },
    { fixedMinimum: 0.7, trackerMinimum: 0.7, caption: "The tracker and fixed range had the same rolling coverage floor: 70.0%." },
    { fixedMinimum: 0.7, trackerMinimum: 0.92, caption: "The tracker’s rolling coverage floor was higher than the fixed range’s: 92.0% vs 70.0%." },
  ])("reports the recorded comparison and distinguishes a tracker that never dipped ($trackerMinimum)", async ({
    fixedMinimum, trackerMinimum, caption,
  }) => {
    const recorded = await fixture<Schema["CrisisReplay"]>("crisis_replay");
    const points = recorded.series.slice(0, 3).map((point, index) => ({
      ...point,
      tracker_coverage: index === 1 ? trackerMinimum : Math.max(recorded.target, trackerMinimum),
      split_coverage: index === 1 ? fixedMinimum : recorded.target,
    }));
    const replay: Schema["CrisisReplay"] = {
      ...recorded, series: points, shock_date: points[1].date,
      summary: {
        ...recorded.summary, split_min_coverage: fixedMinimum, tracker_min_coverage: trackerMinimum,
        recovery_trades_observed: trackerMinimum < recorded.target ? recorded.summary.recovery_trades_observed : null,
      },
    };
    const config = await configWithTolerance(replay.meta, 0.02);
    vi.stubEnv("VITE_API_MODE", "live");
    vi.stubGlobal("fetch", vi.fn(async (path: string) => Response.json(path === "/v1/config" ? config : replay)));
    reduceMotion.mockReturnValue(true);
    renderCrisis();
    expect(await screen.findByText(caption)).toBeTruthy();
    if (trackerMinimum >= recorded.target) {
      expect(await screen.findByText("Stayed within 2 pp of target")).toBeTruthy();
      expect(screen.queryByRole("heading", { name: /Drishti returned to within/ })).toBeNull();
    }
  });

  it("retries a replay failure and renders an empty response without axes", async () => {
    const replay = await fixture<Schema["CrisisReplay"]>("crisis_replay");
    const config = await configWithTolerance(replay.meta, 0.02);
    updateMeta(replay.meta);
    vi.stubEnv("VITE_API_MODE", "live");
    const fetchReplay = vi.fn()
      .mockResolvedValueOnce(Response.json({ code: "REPLAY_FAILED", message: "Replay unavailable." }, { status: 500 }))
      .mockImplementation(async () => Response.json({ ...replay, series: [] }));
    vi.stubGlobal("fetch", vi.fn(async (path: string) => path === "/v1/config" ? Response.json(config) : fetchReplay()));
    renderCrisis();
    expect(await screen.findAllByText("REPLAY_FAILED · Replay unavailable.")).toHaveLength(2);
    await userEvent.click(screen.getAllByRole("button", { name: "Retry" })[0]);
    expect(await screen.findByText("No replay data")).toBeTruthy();
    expect(screen.queryByRole("img")).toBeNull();
    expect(screen.getByRole("link", { name: "Open Calibration Lab" }).getAttribute("href")).toBe("/calibration");
  });
});
