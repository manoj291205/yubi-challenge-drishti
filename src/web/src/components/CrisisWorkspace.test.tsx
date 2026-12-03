import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { CrisisWorkspace } from "./CrisisWorkspace";

describe("crisis workspace", () => {
  it("does not draw a chart without replay data", () => {
    const view = renderToStaticMarkup(<CrisisWorkspace />);
    expect(view).toContain("Crisis replay unavailable");
    expect(view).not.toContain('role="img"');
  });
  it("renders typed replay controls when frames are available", () => {
    const view = renderToStaticMarkup(<CrisisWorkspace points={[{ date: "2026-01-01", split: 0.8, tracker: 0.9 }]} target={0.9} shockDate="2026-01-01" />);
    expect(view).toContain("Coverage race");
    expect(view).toContain("Replay position");
  });
});
