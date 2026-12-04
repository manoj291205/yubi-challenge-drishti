import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, checkQuote, getQuoteExamples, mode, previewConfig } from "./client";

afterEach(() => { vi.unstubAllGlobals(); vi.unstubAllEnvs(); });

describe("API boundary", () => {
  it("defaults to fixture mode without a backend response", () => {
    expect(mode()).toBe("fixtures");
  });
  it("preserves structured API error details", () => {
    const error = new ApiError("COLD_CHANGE", "Restart required", 409);
    expect(error.code).toBe("COLD_CHANGE");
    expect(error.status).toBe(409);
  });
  it("posts the chosen quote, date and alpha in live mode and hides examples", async () => {
    vi.stubEnv("VITE_API_MODE", "live");
    const fetchResponse = vi.fn(async () => Response.json({ verdict: "inside" }));
    vi.stubGlobal("fetch", fetchResponse);
    const request = { isin: "INE9Q1A07NN2", date: "2019-06-28", alpha: 0.05, yield_pct: 12.5 };
    await expect(getQuoteExamples(request.isin)).resolves.toEqual([]);
    await expect(checkQuote(request)).resolves.toMatchObject({ verdict: "inside" });
    expect(fetchResponse).toHaveBeenCalledExactlyOnceWith("/v1/quotes/check", expect.objectContaining({
      method: "POST", body: JSON.stringify(request),
    }));
  });
  it("preserves the recorded command when a cold config edit is rejected", async () => {
    await expect(previewConfig({ changes: { "scenarios.ilfs.nbfc_mult": 3 } })).rejects.toMatchObject({
      code: "cold_change",
      status: 409,
      command: "make run YUBI__data__source=synthetic YUBI__scenarios__ilfs__nbfc_mult=3.0",
    });
  });
});
