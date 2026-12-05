import { useEffect, useMemo, useRef, useState } from "react";
import { useReducedMotion } from "motion/react";
import type { ECharts, EChartsOption } from "echarts";
import { chartColors as colors } from "../theme/echarts";
import type { Schema } from "../api/hooks";
import { basisPoints, bp, date, horizonDays, pct, shortMonth } from "../lib/format";
import { lensAxis, RangeLens, type LensBand } from "./RangeLens";

export function CurveMini({ curve, curve_prev }: Pick<Schema["MarketOverview"], "curve" | "curve_prev">) {
  if (!curve.points.length && !curve_prev.points.length) return <p>No curve observations are available.</p>;
  return <Chart label="G-sec curve today and previous observation" option={{
            grid: { left: 6, right: 42, top: 30, bottom: 22 }, legend: { top: 0 },
            xAxis: { type: "value", axisLabel: { formatter: "{value}y" }, splitLine: { show: false } },
            yAxis: { type: "value", position: "right", scale: true, axisLabel: { formatter: "{value}%" } },
            series: [{ name: "Today", type: "line", showSymbol: false, data: curve.points.map(({ tenor_years, zero_pct }) => [tenor_years, zero_pct]) },
              { name: "20 days ago", type: "line", showSymbol: false, color: colors.muted, lineStyle: { type: "dashed" }, data: curve_prev.points.map(({ tenor_years, zero_pct }) => [tenor_years, zero_pct]) }],
          }} />;
}

export function TradeHistoryChart({ history }: { history: Schema["BondHistory"] }) {
  const [selectedDay, setSelectedDay] = useState("");
  const tradesByDay = new Map<string, number[]>();
  for (const trade of history.trades.filter(({ eligible }) => eligible)) {
    const day = trade.trade_ts.slice(0, 10);
    const spreads = tradesByDay.get(day) ?? [];
    spreads.push(trade.spread_bp);
    tradesByDay.set(day, spreads);
  }
  const comparable = history.bands.filter(({ date: day }) => tradesByDay.has(day)).sort((a, b) => b.date.localeCompare(a.date));
  const active = comparable.find(({ date: day }) => day === selectedDay) ?? comparable[0];
  const spreadAxis = lensAxis(comparable.flatMap(({ date: day, lower_bp, median_bp, upper_bp }) =>
    [lower_bp, median_bp, upper_bp, ...(tradesByDay.get(day) ?? [])]));
  return history.trades.length ? <>
    <Chart label="Historical trades and spread intervals" option={{
        grid: { left: 6, right: 40, top: 8, bottom: 25 },
        xAxis: { type: "time", axisLabel: { hideOverlap: true }, splitLine: { show: false } },
        yAxis: { type: "value", position: "right", scale: true },
        series: [
          { type: "line", stack: "range", symbol: "none", lineStyle: { opacity: 0 }, data: history.bands.map((band) => [band.date, band.lower_bp]) },
          { type: "line", stack: "range", symbol: "none", lineStyle: { opacity: 0 }, areaStyle: { color: colors.band }, data: history.bands.map((band) => [band.date, band.upper_bp - band.lower_bp]) },
          { type: "line", symbol: "none", lineStyle: { color: colors.model }, data: history.bands.map((band) => [band.date, band.median_bp]) },
          { type: "scatter", data: history.trades.map((trade, index) => ({ value: [trade.trade_ts, trade.spread_bp],
            symbol: trade.eligible ? "circle" : "diamond", itemStyle: {
            color: trade.eligible ? (index === history.trades.length - 1 ? colors.coral : colors.neutral) : colors.panel,
            borderColor: colors.neutral, borderWidth: trade.eligible ? 0 : 1,
          } })) },
        ],
      }} />
    {history.trades.some(({ eligible }) => !eligible) &&
      <p className="caption">Hollow diamonds on the timeline are ineligible prints and are excluded from coverage.</p>}
    {active ? <>
      <label className="history-lens-date">Spread on <select value={active.date} onChange={(event) => setSelectedDay(event.target.value)}>
        {comparable.map(({ date: day }) => <option key={day} value={day}>{date(day)}</option>)}
      </select></label>
      <RangeLens label={`Historical spread interval on ${date(active.date)}`} band={[active.lower_bp, active.upper_bp]}
        point={active.median_bp} trades={tradesByDay.get(active.date)} unit="spread" tone="tracker" axis={spreadAxis} />
      <p className="caption">Shared spread scale. Eligible trade dots are filled inside the interval and hollow outside.</p>
    </> : <p className="caption">No eligible trade dates have a matching spread interval.</p>}
  </> : <p>No recorded trade history for this bond.</p>;
}

export function Chart({ label, option, animate = true }: { label: string; option: EChartsOption; animate?: boolean }) {
  const container = useRef<HTMLDivElement>(null);
  const chart = useRef<ECharts | null>(null);
  const reduceMotion = useReducedMotion();
  const chartOption = useMemo<EChartsOption>(() => ({
    color: [colors.model, colors.baseline, colors.neutral],
    animationDuration: 200,
    animationDurationUpdate: 200,
    ...option,
    animation: animate && !reduceMotion,
  }), [option, animate, reduceMotion]);
  const latest = useRef(chartOption);
  function updateOptions(instance: ECharts, options: EChartsOption) {
    instance.setOption(options, { lazyUpdate: true, replaceMerge: ["series"] });
  }

  useEffect(() => {
    const element = container.current;
    if (!element) return;
    let disposed = false;
    let cleanUp: (() => void) | undefined;
    void import("./chartRuntime").then(({ init }) => {
      if (disposed) return;
      const instance = init(element);
      chart.current = instance;
      const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(() => instance.resize());
      cleanUp = () => {
        observer?.disconnect();
        instance.dispose();
        chart.current = null;
      };
      updateOptions(instance, latest.current);
      observer?.observe(element);
    }).catch(() => {
      if (!disposed) element.textContent = "Chart unavailable.";
    });
    return () => { disposed = true; cleanUp?.(); };
  }, []);

  useEffect(() => {
    latest.current = chartOption;
    if (chart.current) updateOptions(chart.current, chartOption);
  }, [chartOption]);

  return <div className="chart" ref={container} role="img" aria-label={label} />;
}

export function FanChart({ points, point, tier }: {
  points: readonly { day: number; band: LensBand | null }[]; point?: string; tier?: Schema["Valuation"]["tier"];
}) {
  if (!points.length) return <p>No intervals available.</p>;
  const axis = lensAxis([...points.flatMap(({ band }) => band ?? []), ...(point === undefined ? [] : [point])]);
  return <>
    {point !== undefined && <p className="caption">Pupil: today’s fair price, held as the reference across horizons.</p>}
    <div className="fan-lenses" role="group" aria-label="Lower and upper clean-price bounds by horizon">
      {points.map(({ day, band }) => <div className="fan-lens" key={day}>
        <code>{horizonDays(day)}</code>
        <RangeLens label={`Clean-price bounds ${horizonDays(day)}`} band={band} point={point} axis={axis} tone={tier} />
      </div>)}
    </div>
  </>;
}

export function WaterfallBar({ steps }: { steps: readonly { label: string; start: number; end: number }[] }) {
  if (!steps.length) return <p>No price adjustments available.</p>;
  const endpoints = steps.flatMap((step) => step.start === 0 ? [step.end] : [step.start, step.end]);
  const floor = Math.floor(Math.min(...endpoints) / 20) * 20 - 20;
  return <Chart label="Spread changes by valuation step" option={{
    grid: { left: 36, right: 8, top: 20, bottom: 5 },
    xAxis: { type: "category", data: steps.map(({ label }) => label), axisLabel: { show: false }, axisTick: { show: false } },
    yAxis: { type: "value", min: floor, scale: true },
    tooltip: { formatter: (params) => {
      const index = Array.isArray(params) ? params[0]?.dataIndex : params.dataIndex;
      const step = index === undefined ? undefined : steps[index];
      return step ? `${bp(step.start)} → ${bp(step.end)}` : "";
    } },
    series: [
      { type: "bar", stack: "spread", stackStrategy: "all", silent: true, itemStyle: { opacity: 0 }, data: steps.map(({ start, end }) => start === 0 ? floor : Math.min(start, end)) },
      { type: "bar", stack: "spread", stackStrategy: "all", data: steps.map(({ start, end }, index) => ({
        value: start === 0 ? end - floor : Math.abs(end - start),
        itemStyle: { color: index === 0 ? colors.neutral : index === steps.length - 1 ? colors.model : colors.intermediate },
      })) },
    ],
  }} />;
}

export function Heatmap({ cells, onCell }: {
  cells: readonly { sector: string; rating: string; spread: number; change?: number }[];
  onCell: (sector: string, rating: string) => void;
}) {
  if (!cells.length) return <p>No market spreads available.</p>;
  const sectors = [...new Set(cells.map(({ sector }) => sector))];
  const ratings = [...new Set(cells.map(({ rating }) => rating))];
  const min = Math.min(...cells.map(({ spread }) => spread));
  const max = Math.max(...cells.map(({ spread }) => spread));
  return (
    <div className="table-scroll">
      <table>
        <caption>Spread over G-sec (bp)</caption>
        <thead><tr><th scope="col">Sector</th>{ratings.map((rating) => <th key={rating} scope="col">{rating}</th>)}</tr></thead>
        <tbody>{sectors.map((sector) => <tr key={sector}><th scope="row">{sector}</th>{ratings.map((rating) => {
          const cell = cells.find((entry) => entry.sector === sector && entry.rating === rating);
          const change = cell?.change === undefined ? "" : basisPoints(cell.change, true);
          return <td key={rating}>{cell ? <button className={cell.spread === max ? "heat-cell heat-cell--widest" : "heat-cell"} style={{ background: `color-mix(in srgb, var(--color-chart-ours) ${8 + (cell.spread - min) / (max - min || 1) * 36}%, var(--color-panel))` }}
            aria-label={`${basisPoints(cell.spread)}${change ? ` ${change}` : ""} (${sector} ${rating}, spread and change in basis points)`}
            onClick={() => onCell(sector, rating)}>{basisPoints(cell.spread)}{change && <> <small>{change}</small></>}</button> : "—"}</td>;
        })}</tr>)}</tbody>
      </table>
    </div>
  );
}

export function ReliabilityChart({ points }: { points: readonly { nominal: number; empirical: number; low: number; high: number }[] }) {
  if (!points.length) return <p>No calibration results available.</p>;
  const floor = Math.max(0, Math.floor(Math.min(...points.map(({ nominal, low }) => Math.min(nominal, low))) * 20) / 20);
  return <Chart label="Nominal versus measured coverage with Clopper–Pearson intervals" option={{
    grid: { left: 4, right: 47, top: 16, bottom: 28 },
    tooltip: { trigger: "axis", valueFormatter: (value) => typeof value === "number" ? pct(value) : "" },
    xAxis: { type: "value", min: floor, max: 1, splitLine: { show: false }, axisLabel: { formatter: (value: number) => pct(value) } },
    yAxis: { type: "value", min: floor, max: 1, position: "right", axisLabel: { formatter: (value: number) => pct(value) } },
    series: [
      { name: "Target", type: "line", lineStyle: { type: "dashed", color: colors.neutral }, symbol: "none", data: [[floor, floor], [1, 1]] },
      { name: "Confidence interval", type: "line", color: colors.model, symbol: "none", connectNulls: false,
        data: points.flatMap(({ nominal, low, high }) => [[nominal, low], [nominal, high], [nominal, null]]) },
      { name: "Measured", type: "scatter", color: colors.model, data: points.map(({ nominal, empirical }) => [nominal, empirical]) },
    ],
  }} />;
}

export function CoverageRace({ replay, frame }: { replay: Schema["CrisisReplay"]; frame: number }) {
  const { series: points, target, shock_date: shockDate } = replay;
  if (!points.length) return <p>No replay data available.</p>;
  const dates = points.map((point) => point.date);
  const visible = points.slice(0, frame + 1);
  const current = visible.at(-1);
  const axisFont = { fontFamily: "JetBrains Mono", fontSize: 10, color: colors.neutral };
  const currentDate = current?.date;
  const inPeriod = dates.includes(shockDate);
  const floor = Math.max(0, Math.floor(Math.min(target, replay.summary.split_min_coverage, replay.summary.tracker_min_coverage) * 10) / 10);
  const ticks = { color: colors.grid };
  function lines(key: "tracker_coverage" | "split_coverage" | "tracker_width_bp" | "split_width_bp", name: string, grid: 0 | 1) {
    const color = key.startsWith("tracker") ? colors.model : colors.baseline;
    return {
      id: key,
      name,
      type: "line" as const,
      xAxisIndex: grid, yAxisIndex: grid,
      color, showSymbol: false,
      data: visible.map((point) => point[key]),
      ...(key === "tracker_width_bp" ? { areaStyle: { color: colors.band, opacity: 1 } } : {}),
      endLabel: {
        show: grid === 0 && current?.[key] != null,
        formatter: () => {
          const value = current?.[key];
          return value == null ? "" : `${name} ${pct(value)}`;
        },
        color: key.startsWith("tracker") ? colors.blueText : colors.reviewText,
        fontSize: 11,
      },
      labelLayout: { moveOverlap: "shiftY" as const },
    };
  }
  const shockMarker = inPeriod ? [{ xAxis: shockDate, name: `IL&FS default · ${date(shockDate)}` }] : [];
  return <Chart label="Rolling coverage and range width for Drishti and the fixed range" animate={false} option={{
    grid: [
      { left: 4, right: 119, top: 30, bottom: "40%" },
      { left: 4, right: 119, top: "74%", bottom: "9%" },
    ],
    tooltip: { trigger: "axis" },
    xAxis: [
      { type: "category", data: dates, boundaryGap: false, axisTick: { show: false },
        axisLine: { lineStyle: ticks },
        axisLabel: { ...axisFont, interval: (index) => !index || dates[index].slice(0, 7) !== dates[index - 1].slice(0, 7), formatter: shortMonth } },
      { type: "category", gridIndex: 1, data: dates, boundaryGap: false, axisLabel: { show: false }, axisTick: { show: false },
        axisLine: { lineStyle: ticks } },
    ],
    yAxis: [
      { type: "value", min: floor, max: 1, position: "right", splitLine: { lineStyle: ticks },
        axisLabel: { ...axisFont, formatter: (value: number) => pct(value) } },
      { type: "value", gridIndex: 1, min: 0, max: Math.ceil(Math.max(...points.flatMap((point) => [point.tracker_width_bp, point.split_width_bp])) / 20) * 20,
        position: "right", axisLabel: { show: false }, splitLine: { show: false } },
    ],
    series: [{
      ...lines("tracker_coverage", "Drishti", 0),
      markLine: {
        symbol: "none",
        lineStyle: { color: colors.neutral, type: "dashed" },
        label: { color: colors.neutral, fontSize: 11, formatter: "{b}" },
        data: [
          { yAxis: target, name: `${pct(target)} promised`, label: { show: false } },
          ...shockMarker.map((marker) => ({ ...marker, label: { position: "end" as const, align: "left" as const, rotate: 0 } })),
          ...(currentDate && currentDate !== shockDate ? [{ xAxis: currentDate, lineStyle: { type: "solid" as const }, label: { show: false } }] : []),
        ],
      },
    }, lines("split_coverage", "Fixed range", 0), {
      ...lines("tracker_width_bp", "Drishti", 1),
      markLine: { symbol: "none", label: { show: false }, lineStyle: { color: colors.neutral }, data: shockMarker },
    }, lines("split_width_bp", "Fixed range", 1)],
  }} />;
}
