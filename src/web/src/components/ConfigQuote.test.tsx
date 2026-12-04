import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { ConfigPanel } from "./ConfigPanel";

describe("config controls", () => {
  it("renders unavailable config controls without pretending to apply", () => {
    const view = renderToStaticMarkup(<ConfigPanel onClose={() => undefined} />);
    expect(view).toContain("95% coverage");
    expect(view).toContain("unavailable");
  });
});
