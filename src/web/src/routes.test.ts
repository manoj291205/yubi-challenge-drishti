import { describe, expect, it } from "vitest";
import { normalizeIsin, resolveRoute, routes } from "./routes";

describe("workspace routes", () => {
  it.each(routes)("resolves %s", (route) => expect(resolveRoute(route)).toBe(route));
  it("accepts bond deep links and rejects unknown paths", () => {
    expect(resolveRoute("/bond/INE000A01000")).toBe("/bond");
    expect(resolveRoute("/bond/short")).toBeNull();
    expect(resolveRoute("/unknown")).toBeNull();
  });
  it("normalizes ISIN input before routing", () => {
    expect(normalizeIsin(" ine000a01000 ")).toBe("INE000A01000");
    expect(normalizeIsin("INE000/01000")).toBeNull();
  });
});
