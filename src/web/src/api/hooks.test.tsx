// @vitest-environment jsdom
import { act, cleanup, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, expect, it, vi } from "vitest";
import { get } from "./client";
import { useFixture } from "./hooks";
import { updateMeta } from "../state/store";

vi.mock("./client", () => ({ mode: () => "fixtures", get: vi.fn(), checkQuote: vi.fn() }));
afterEach(cleanup);

it("refetches a mounted panel when the config hash changes and updates status metadata", async () => {
  const firstMeta = { config_hash: "initial", as_of: "2019-06-28", pipeline_seconds: 12 };
  updateMeta(firstMeta);
  vi.mocked(get).mockResolvedValueOnce({ meta: firstMeta, pipeline_seconds: 12 }).mockResolvedValueOnce({
    meta: { config_hash: "updated", as_of: "2019-06-27" }, pipeline_seconds: 13,
  });
  const queries = new QueryClient();
  function HealthPanel() {
    const health = useFixture<"Health">("/health");
    return <output>{health.data?.pipeline_seconds ?? "Loading pipeline"}</output>;
  }
  render(<QueryClientProvider client={queries}><HealthPanel /></QueryClientProvider>);
  await screen.findByText("12");
  act(() => updateMeta({ config_hash: "updated" }));
  await screen.findByText("13");
  await waitFor(() => expect(get).toHaveBeenCalledTimes(2));
});
