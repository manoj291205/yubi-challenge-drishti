// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeAll, expect, it, vi } from "vitest";
import { App } from "./App";

vi.mock("./components/chartRuntime", () => ({
  init: () => ({ setOption: vi.fn(), resize: vi.fn(), dispose: vi.fn() }),
}));

beforeAll(() => {
  // jsdom exposes <dialog> without the native open and close operations.
  if (!HTMLDialogElement.prototype.showModal) {
    Object.defineProperties(HTMLDialogElement.prototype, {
      showModal: { value(this: HTMLDialogElement) { this.open = true; } },
      close: { value(this: HTMLDialogElement) { this.open = false; } },
    });
  }
});

function renderApp(path = "/") {
  window.history.replaceState(null, "", path);
  render(<QueryClientProvider client={new QueryClient()}><App /></QueryClientProvider>);
}

afterEach(() => {
  cleanup();
  window.history.replaceState(null, "", "/");
});

it("uses the eye mark in the Drishti home link", () => {
  renderApp();
  const logo = screen.getByRole("link", { name: "Drishti home" });
  expect(logo.querySelector("svg.lucide-eye")?.getAttribute("width")).toBe("16");
});

it("closes Live config on Escape and restores focus to its button", async () => {
  const user = userEvent.setup();
  renderApp();
  const trigger = screen.getByRole("button", { name: "Live config" });
  await user.click(trigger);
  const drawer = screen.getByRole("dialog", { name: "Live config" });
  within(drawer).getAllByRole("button", { name: /^Close$/ })[0].focus();
  expect(document.activeElement).not.toBe(trigger);
  await user.keyboard("{Escape}");
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  expect(document.activeElement).toBe(trigger);
});

it("opens bond search with slash and closes it with Escape", async () => {
  const user = userEvent.setup();
  renderApp();
  await user.keyboard("/");
  expect(screen.getByRole("dialog", { name: "Search bonds" })).toBeTruthy();
  expect(document.activeElement).toBe(screen.getByRole("textbox", { name: "ISIN or issuer" }));
  await user.keyboard("{Escape}");
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
});

it("announces no matches only for a non-empty search", async () => {
  renderApp();
  expect(screen.queryByText("No bonds match “”.")).toBeNull();
  await userEvent.keyboard("/");
  const search = within(screen.getByRole("dialog", { name: "Search bonds" }));
  expect(search.queryByText("No bonds match “”.")).toBeNull();
  const input = search.getByRole("textbox", { name: "ISIN or issuer" });
  fireEvent.change(input, { target: { value: "zz-no-matching-issuer" } });
  expect(await search.findByText("No bonds match “zz-no-matching-issuer”.")).toBeTruthy();
  fireEvent.change(input, { target: { value: "   " } });
  expect(search.queryByText(/No bonds match/)).toBeNull();
});

it("removes the guided demo step from the URL on Escape", async () => {
  renderApp("/?tour=1&asof=2019-06-28");
  expect(screen.getByText(/Guided demo · 1 of 9/)).toBeTruthy();
  await userEvent.keyboard("{Escape}");
  expect(new URLSearchParams(location.search).has("tour")).toBe(false);
  expect(new URLSearchParams(location.search).get("asof")).toBe("2019-06-28");
});

it("restores the fifth step from the URL and opens its preset preview", async () => {
  const user = userEvent.setup();
  renderApp("/calibration?tour=5");
  const drawer = screen.getByRole("dialog", { name: "Live config" });
  expect(within(drawer).getByText("Guided demo · 5 of 9")).toBeTruthy();
  expect(await within(drawer).findByText("95.1%")).toBeTruthy();
  await user.click(within(drawer).getByRole("button", { name: "Back" }));
  expect(new URLSearchParams(location.search).get("tour")).toBe("4");
  expect(screen.queryByRole("dialog")).toBeNull();
});

it("shows the sample size and AMFI test from the Home responses", async () => {
  renderApp();
  expect(await screen.findByText("of 3,054 test trades landed inside the promised 90.0% interval.")).toBeTruthy();
  expect(screen.getByText(/including AMFI \(p = 0\.0093\)/)).toBeTruthy();
});

it("discloses the synthetic data and calibration source near the hero", () => {
  renderApp();
  const hero = screen.getByRole("heading", { level: 1 }).closest("section")!;
  expect(within(hero).getByText("Synthetic data calibrated to published Indian market numbers.")).toBeTruthy();
});

it("distinguishes the rolling coverage floors from the tracker quantile trade count on Home", async () => {
  renderApp();
  expect(await screen.findByText("21 trades")).toBeTruthy();
  expect(screen.getByText("Trades for the tracker quantile to reach the post-shock level.")).toBeTruthy();
  expect(screen.getByText("The tracker’s rolling coverage floor was higher than the fixed range’s: 83.1% vs 65.2%.")).toBeTruthy();
});
