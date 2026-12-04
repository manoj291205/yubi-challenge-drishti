// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { Calibration } from "./Calibration";

vi.mock("../components/chartRuntime", () => ({
  init: () => ({ setOption: vi.fn(), resize: vi.fn(), dispose: vi.fn() }),
}));

afterEach(cleanup);

it("offers exactly the evaluated calibration stops of 80%, 90% and 95%", async () => {
  render(<QueryClientProvider client={new QueryClient()}><Calibration openConfig={() => undefined} /></QueryClientProvider>);
  const slider = await screen.findByRole("slider", { name: "Try a stricter promise" });
  expect(slider.getAttribute("min")).toBe("0");
  expect(slider.getAttribute("max")).toBe("2");
  expect(slider.getAttribute("step")).toBe("1");
  expect(screen.queryByText("99.0%")).toBeNull();
});
