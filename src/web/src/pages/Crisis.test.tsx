// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fixture } from "../api/fixtures";
import type { Schema } from "../api/hooks";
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
vi.mock("motion/react", () => ({ useReducedMotion: reduceMotion }));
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

afterEach(() => {
  cleanup();
  updateMeta({ config_hash: "—" });
  reduceMotion.mockReturnValue(false);
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe("Crisis Replay", () => {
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
    expect(screen.getByText("Drishti returns to the promised coverage.")).toBeTruthy();
    const stats = screen.getByRole("complementary", { name: "Replay statistics" });
    expect(within(stats).getByText("21 trades")).toBeTruthy();
    expect(within(stats).getByText("≈ 21.6 trades")).toBeTruthy();
    expect(within(stats).getByText("110 trades")).toBeTruthy();
    expect(chartInit).toHaveBeenCalledOnce();
    expect(setOption.mock.calls.length).toBeGreaterThan(1);
  });

  it("offers a static chart and scrubber when reduced motion is enabled", async () => {
    reduceMotion.mockReturnValue(true);
    renderCrisis();
    await screen.findByText("Drishti returns to the promised coverage.");
    expect(screen.queryByRole("button", { name: "Play" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Jump to shock" })).toBeNull();
    fireEvent.change(screen.getByRole("slider"), { target: { value: "0" } });
    expect(screen.getByText("Before the shock, coverage tracks the target.")).toBeTruthy();
  });

  it("retries a replay failure and renders an empty response without axes", async () => {
    const replay = await fixture<Schema["CrisisReplay"]>("crisis_replay");
    vi.stubEnv("VITE_API_MODE", "live");
    vi.stubGlobal("fetch", vi.fn()
      .mockResolvedValueOnce(Response.json({ code: "REPLAY_FAILED", message: "Replay unavailable." }, { status: 500 }))
      .mockImplementation(async () => Response.json({ ...replay, series: [] })));
    renderCrisis();
    expect(await screen.findAllByText("REPLAY_FAILED · Replay unavailable.")).toHaveLength(2);
    await userEvent.click(screen.getAllByRole("button", { name: "Retry" })[0]);
    expect(await screen.findByText("No replay data")).toBeTruthy();
    expect(screen.queryByRole("img")).toBeNull();
    expect(screen.getByRole("link", { name: "Open Calibration Lab" }).getAttribute("href")).toBe("/calibration");
  });
});
