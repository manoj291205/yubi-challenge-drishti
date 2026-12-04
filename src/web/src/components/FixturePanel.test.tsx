import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../api/client";
import { FixturePanel } from "./FixturePanel";

describe("panel states", () => {
  const retry = vi.fn();

  it("keeps the panel title while withholding results on initial load", () => {
    const html = renderToStaticMarkup(<FixturePanel title="Market today" pending error={null} retry={retry}>Traded today</FixturePanel>);
    expect(html).toContain("Market today");
    expect(html).toContain("Loading market today");
    expect(html).not.toContain("Traded today");
  });

  it("shows the error code and message with a retry action", () => {
    const html = renderToStaticMarkup(<FixturePanel title="Trades vs past intervals" pending={false}
      error={new ApiError("history_unavailable", "Historical trades cannot be loaded.", 500)} retry={retry}
    >Trade history chart</FixturePanel>);
    expect(html).toContain("history_unavailable · Historical trades cannot be loaded.");
    expect(html).toContain(">Retry</button>");
    expect(html).not.toContain("Trade history chart");
  });
});
