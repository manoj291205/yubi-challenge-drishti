import { describe, expect, it } from "vitest";
import { ApiError, mode } from "./client";

describe("API boundary", () => {
  it("defaults to fixture mode without a backend response", () => {
    expect(mode()).toBe("fixtures");
  });
  it("preserves structured API error details", () => {
    const error = new ApiError("COLD_CHANGE", "Restart required", 409);
    expect(error.code).toBe("COLD_CHANGE");
    expect(error.status).toBe(409);
  });
});
