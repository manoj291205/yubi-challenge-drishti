// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import * as client from "../api/client";
import { fixture } from "../api/fixtures";
import type { Schema } from "../api/hooks";
import { useFixture } from "../api/hooks";
import { useAppState } from "../state/store";
import { ConfigPanel } from "./ConfigPanel";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

function renderDrawer() {
  const completed = vi.fn();
  const closed = vi.fn();
  function MountedPage() {
    const { meta } = useAppState();
    const health = useFixture<"Health">("/health");
    return <output>Config {meta.config_hash} · {health.data?.pipeline_seconds}</output>;
  }
  render(<QueryClientProvider client={new QueryClient()}>
    <MountedPage /><ConfigPanel onClose={closed} onCompleted={completed} />
  </QueryClientProvider>);
  return { completed, closed };
}

describe("Live config drawer", () => {
  it("explains the unavailable AA-only preset without requesting a preview", async () => {
    const preview = vi.spyOn(client, "previewConfig");
    renderDrawer();
    const preset = await screen.findByRole("button", { name: "AA bonds only" }) as HTMLButtonElement;
    expect(preset.disabled).toBe(true);
    expect(screen.getByText("This configuration has no AA-only rating filter.").id).toBe(preset.getAttribute("aria-describedby"));
    await userEvent.click(preset);
    expect(preview).not.toHaveBeenCalled();
  });

  it("locks cold fields and displays the command and missing coverage for the lot-size preview", async () => {
    renderDrawer();
    expect(screen.getByText("Loading live settings")).toBeTruthy();
    await userEvent.click(await screen.findByText("Needs full rerun"));
    expect((screen.getByRole("spinbutton", { name: /NBFC spread multiplier/ }) as HTMLInputElement).disabled).toBe(true);
    expect(screen.getByText("make run YUBI__scenarios__ilfs__nbfc_mult=2")).toBeTruthy();
    await userEvent.click(screen.getByRole("button", { name: "Lower lot size" }));
    await screen.findByText(/no_sample_preview ·/);
    expect((screen.getByRole("button", { name: "Apply to all pages" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("renders a distinct override command using each cold field's current value", async () => {
    renderDrawer();
    await userEvent.click(await screen.findByText("Needs full rerun"));
    for (const command of [
      "make run YUBI__scenarios__ilfs__nbfc_mult=2",
      "make run YUBI__scenarios__ilfs__ramp_days=40",
      "make run YUBI__model__quantiles=\"'[0.1,0.5,0.9]'\"",
      "make run YUBI__seed=20261204",
    ]) {
      expect(screen.getByText(command)).toBeTruthy();
    }
  });

  it("offers a rerun command when the live server classifies lower lot size as cold", async () => {
    const view = await fixture<Schema["ConfigView"]>("config");
    const config = { ...view, fields: view.fields.map((field) =>
      field.key === "eligibility.min_lot_cr" ? { ...field, reload: "cold" } : field) };
    const fetchResponse = vi.fn(async (path: string) => Response.json(path === "/v1/config" ? config : { meta: view.meta, entries: [] }));
    vi.stubEnv("VITE_API_MODE", "live");
    vi.stubGlobal("fetch", fetchResponse);
    renderDrawer();
    await userEvent.click(await screen.findByRole("button", { name: "Lower lot size" }));
    expect(screen.getByText("make run YUBI__eligibility__min_lot_cr=2.5")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Apply to all pages" })).toBeNull();
    expect(fetchResponse.mock.calls.some(([path]) => path === "/v1/config/preview")).toBe(false);
  });

  it("preserves the raw text value when building a cold override", async () => {
    const view = await fixture<Schema["ConfigView"]>("config");
    const fields = [
      { key: "backtest.start", value: "2018-08-01" },
      { key: "data.dir", value: "sample data/market" },
    ].map((field) => ({ ...field, type: "string", reload: "cold", description: field.key }));
    vi.stubEnv("VITE_API_MODE", "live");
    vi.stubGlobal("fetch", vi.fn(async (path: string) => Response.json(
      path === "/v1/config" ? { ...view, fields } : { meta: view.meta, entries: [] },
    )));
    renderDrawer();
    await userEvent.click(await screen.findByText("Needs full rerun"));
    expect(screen.getByText("make run YUBI__backtest__start=2018-08-01")).toBeTruthy();
    expect(screen.getByText("make run YUBI__data__dir=\"'sample data/market'\"")).toBeTruthy();
  });

  it("previews, applies, refetches a mounted page, expands history and rolls back the recorded change", async () => {
    const get = vi.spyOn(client, "get");
    const { completed } = renderDrawer();
    await screen.findByText("Initial config");
    const healthCalls = () => get.mock.calls.filter(([path]) => path === "/health").length;
    const initialCount = healthCalls();
    await userEvent.click(screen.getByRole("button", { name: "95% coverage" }));
    await screen.findByText("95.1%");
    expect(screen.queryByText(/^Config b81d44/)).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Apply to all pages" }));
    await waitFor(() => expect(completed).toHaveBeenCalledWith("Applied in 74.9 ms · b81d44c0e7a2"));
    await screen.findByText(/^Config b81d44c0e7a2/);
    await waitFor(() => expect(healthCalls()).toBeGreaterThan(initialCount));
    expect(screen.getByText("Settings applied")).toBeTruthy();
    await userEvent.click(screen.getByRole("button", { name: "Older" }));
    expect(screen.getByText("Initial config")).toBeTruthy();
    await userEvent.click(screen.getByRole("button", { name: "Roll back latest change" }));
    await waitFor(() => expect(completed).toHaveBeenCalledWith("Rolled back to 3f9c1a7be204"));
    await screen.findByText(/^Config 3f9c1a7be204/);
  });

  it("shows a structured config load failure and retries into the empty view", async () => {
    vi.stubEnv("VITE_API_MODE", "live");
    vi.stubGlobal("fetch", vi.fn(async (path: string) => path.endsWith("/config")
      ? Response.json({ code: "CONFIG_ERROR", message: "Settings unavailable." }, { status: 500 })
      : Response.json({})));
    renderDrawer();
    await screen.findByText("CONFIG_ERROR · Settings unavailable.");
    vi.stubGlobal("fetch", vi.fn(async () => Response.json({ fields: [] })));
    await userEvent.click(screen.getByRole("button", { name: "Retry" }));
    await screen.findByText("No editable settings are available.");
  });

  it("validates a typed alpha before sending it to the preview endpoint", async () => {
    const preview = vi.spyOn(client, "previewConfig");
    renderDrawer();
    const alpha = await screen.findByRole("spinbutton", { name: "Coverage promise" });
    fireEvent.change(alpha, { target: { value: "1" } });
    expect(screen.getByText("Enter an allowed value for Coverage promise.")).toBeTruthy();
    expect(screen.queryByText("95.1%")).toBeNull();
    expect(preview).not.toHaveBeenCalled();
  });
});
