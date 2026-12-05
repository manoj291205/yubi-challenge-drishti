// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { fixture } from "../api/fixtures";
import type { Schema } from "../api/hooks";
import { lensAxis, RangeLens } from "./RangeLens";
import { FanChart, TradeHistoryChart } from "./Charts";

const { setOption } = vi.hoisted(() => ({ setOption: vi.fn() }));
vi.mock("./chartRuntime", () => ({ init: () => ({ setOption, resize: vi.fn(), dispose: vi.fn() }) }));
afterEach(cleanup);

function edges(lens: Element) {
  return Array.from(lens.querySelectorAll(".range-lens__edge"), (edge) => Number(edge.getAttribute("x1")));
}

it("makes the opening proportional to band width and fixes both pupils on the shared fan axis", () => {
  render(<FanChart point="101" tier="review" points={[
    { day: 0, band: ["99", "103"] }, { day: 5, band: ["97", "105"] },
  ]} />);
  const [today, future] = screen.getAllByRole("img");
  const [left, right] = edges(today);
  const [futureLeft, futureRight] = edges(future);
  expect(right - left).toBeCloseTo((futureRight - futureLeft) / 2);
  expect(today.querySelector(".range-lens__opening")?.getAttribute("d")).toMatch(/^M .* Q .* Q .* Z$/);
  expect(today.querySelector(".range-lens__pupil")?.getAttribute("cx")).toBe(future.querySelector(".range-lens__pupil")?.getAttribute("cx"));
});

it("places the pupil by clean price even above the safe integer range", () => {
  const lower = "123456789123456789.4101";
  const upper = "123456789123456789.4109";
  const point = "123456789123456789.4103";
  render(<RangeLens label="Price lens" band={[lower, upper]} point={point} />);
  const lens = screen.getByRole("img");
  const [left, right] = edges(lens);
  const pupil = Number(lens.querySelector(".range-lens__pupil")?.getAttribute("cx"));
  expect((pupil - left) / (right - left)).toBeCloseTo(0.25);
});

it.each([
  ["quote_check_rich", "rich"],
  ["quote_check_cheap", "cheap"],
  ["quote_check_inside", "inside"],
] as const)("positions the %s quote relative to the actual opening", async (name, verdict) => {
  const quote = await fixture<Schema["QuoteCheck"]>(name);
  if (!quote.band) throw new Error("Expected a quote with a band");
  render(<RangeLens label="Checked price" band={quote.band.clean_price} point={quote.point.clean_price} quote={quote} />);
  const lens = screen.getByRole("img");
  const [left, right] = edges(lens);
  const markerPath = lens.querySelector(`.range-lens__quote--${verdict}`)?.getAttribute("d");
  expect(markerPath).toBeTruthy();
  const marker = Number(markerPath?.split(" ")[1]);
  if (verdict === "inside") expect((marker - left) / (right - left)).toBeCloseTo(1 - (quote.band_position ?? 0));
  else if (verdict === "rich") expect(marker).toBeGreaterThan(right);
  else expect(marker).toBeLessThan(left);
});

it("keeps a dashed pupil for a null band and omits the opening", () => {
  render(<RangeLens label="Price lens" band={null} point="98.72" />);
  const lens = screen.getByRole("img");
  expect(lens.querySelector(".range-lens__opening")).toBeNull();
  expect(lens.querySelector(".range-lens__pupil--unavailable")).toBeTruthy();
  expect(screen.getByText("No interval: not enough comparable trades.")).toBeTruthy();
});

it("uses the interval edges to distinguish caught and missed historical trades", () => {
  render(<RangeLens label="Historical spread" band={[100, 125]} point={115} trades={[96, 105, 128]} unit="spread" />);
  const lens = screen.getByRole("img", { name: /1 caught, 2 missed/ });
  const [left, right] = edges(lens);
  const caught = Number(lens.querySelector(".range-lens__trade--caught")?.getAttribute("cx"));
  const missed = Array.from(lens.querySelectorAll(".range-lens__trade--missed"), (dot) => Number(dot.getAttribute("cx")));
  expect(caught).toBeGreaterThan(left);
  expect(caught).toBeLessThan(right);
  expect(missed[0]).toBeLessThan(left);
  expect(missed[1]).toBeGreaterThan(right);
});

it("counts only eligible prints and uses only their matched dates and spreads for the history lens", async () => {
  const recorded = await fixture<Schema["BondHistory"]>("bond_history");
  const trade = recorded.trades[0];
  render(<TradeHistoryChart history={{
    ...recorded,
    bands: [
      { date: "2019-05-13", lower_bp: 100, median_bp: 110, upper_bp: 120 },
      { date: "2019-05-14", lower_bp: 200, median_bp: 210, upper_bp: 220 },
    ],
    trades: [
      { ...trade, trade_ts: "2019-05-13T09:00:00+05:30", eligible: true, spread_bp: 105 },
      { ...trade, trade_ts: "2019-05-13T10:00:00+05:30", eligible: false, spread_bp: 300 },
      { ...trade, trade_ts: "2019-05-14T10:00:00+05:30", eligible: false, spread_bp: 210 },
    ],
  }} />);
  const lens = screen.getByRole("img", { name: /13 May 2019.*1 caught, 0 missed/ });
  const [left, right] = edges(lens);
  expect(right - left).toBe(236);
  expect(lens.querySelectorAll(".range-lens__trade")).toHaveLength(1);
  expect(screen.queryByRole("option", { name: "14 May 2019" })).toBeNull();
  expect(screen.getByText(/Hollow diamonds.*excluded from coverage/)).toBeTruthy();
  await waitFor(() => expect(setOption).toHaveBeenCalledWith(expect.objectContaining({
    series: expect.arrayContaining([expect.objectContaining({
      type: "scatter",
      data: [
        expect.objectContaining({ symbol: "circle" }),
        expect.objectContaining({ symbol: "diamond" }),
        expect.objectContaining({ symbol: "diamond" }),
      ],
    })]),
  }), expect.anything()));
});

it("represents reported replay widths on one basis-point scale without pupils", () => {
  const axis = lensAxis([0, 200]);
  render(<>
    <RangeLens label="Tracker width" band={[0, 140]} unit="width" axis={axis} />
    <RangeLens label="Fixed width" band={[0, 100]} unit="width" axis={axis} />
  </>);
  const [tracker, fixed] = screen.getAllByRole("img");
  const radius = (lens: Element) => Number(lens.querySelector(".range-lens__opening")?.getAttribute("d")?.split(" ")[6]) - 12;
  expect(radius(tracker) / radius(fixed)).toBeCloseTo(1.4);
  expect(tracker.querySelector("circle")).toBeNull();
  expect(fixed.getAttribute("aria-label")).toBe("Fixed width. 100 bp");
});
