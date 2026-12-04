import { useEffect, useRef } from "react";
import type { EChartsOption } from "echarts";
import { chartColors as colors } from "../theme/echarts";

export function Chart({ label, option }: { label: string; option: EChartsOption }) {
  const container = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const element = container.current;
    if (!element) return;
    let disposed = false;
    let cleanUp: (() => void) | undefined;
    void import("./chartRuntime").then(({ init }) => {
      if (disposed) return;
      const chart = init(element);
      const observer = new ResizeObserver(() => chart.resize());
      cleanUp = () => { observer.disconnect(); chart.dispose(); };
      chart.setOption({ color: [colors.model, colors.baseline, colors.neutral], ...option, animation: false });
      observer.observe(element);
    }).catch(() => {
      if (!disposed) element.textContent = "Chart unavailable.";
    });
    return () => { disposed = true; cleanUp?.(); };
  }, [option]);

  return <div className="chart" ref={container} role="img" aria-label={label} />;
}

export function FanChart({ points, point }: { points: readonly { day: number; low: number; high: number }[]; point?: number }) {
  if (!points.length) return <p>No intervals available.</p>;
  return <Chart label="Lower and upper clean-price bounds by horizon" option={{
    grid: { left: 4, right: 34, top: 12, bottom: 23 },
    tooltip: { trigger: "axis" },
    xAxis: { type: "category", boundaryGap: false, data: points.map(({ day }) => day === 0 ? "Today" : `+${day} d`), axisTick: { show: false } },
    yAxis: { type: "value", position: "right", scale: true },
    series: [
      { name: "Lower bound", type: "line", stack: "band", showSymbol: false, lineStyle: { opacity: 0 }, data: points.map(({ low }) => low) },
      { name: "Range width", type: "line", stack: "band", showSymbol: false, lineStyle: { opacity: 0 }, areaStyle: { color: colors.band, opacity: 1 }, data: points.map(({ low, high }) => high - low) },
      { name: "Fair price", type: "line", showSymbol: false, color: colors.model, data: points.map(({ low, high }) => point ?? (low + high) / 2) },
    ],
  }} />;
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
      return step ? `${step.start} → ${step.end} bp` : "";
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
          return <td key={rating}>{cell ? <button className={cell.spread === max ? "heat-cell heat-cell--widest" : "heat-cell"} style={{ background: `color-mix(in srgb, var(--color-chart-ours) ${8 + (cell.spread - min) / (max - min || 1) * 36}%, var(--color-panel))` }}
            aria-label={`${sector} ${rating}, ${cell.spread} bp`} onClick={() => onCell(sector, rating)}>{cell.spread}{cell.change !== undefined && <small>{cell.change > 0 ? "+" : ""}{cell.change}</small>}</button> : "—"}</td>;
        })}</tr>)}</tbody>
      </table>
    </div>
  );
}

export function ReliabilityChart({ points }: { points: readonly { nominal: number; empirical: number; low: number; high: number }[] }) {
  if (!points.length) return <p>No calibration results available.</p>;
  return <Chart label="Nominal versus measured coverage with Clopper–Pearson intervals" option={{
    legend: {},
    tooltip: { trigger: "axis" },
    xAxis: { type: "value", name: "Nominal", min: 0, max: 1 },
    yAxis: { type: "value", name: "Measured", min: 0, max: 1 },
    series: [
      { name: "Target", type: "line", lineStyle: { type: "dashed", color: colors.neutral }, symbol: "none", data: [[0, 0], [1, 1]] },
      { name: "Confidence interval", type: "line", color: colors.model, symbol: "none", connectNulls: false,
        data: points.flatMap(({ nominal, low, high }) => [[nominal, low], [nominal, high], [nominal, null]]) },
      { name: "Measured", type: "scatter", color: colors.model, data: points.map(({ nominal, empirical }) => [nominal, empirical]) },
    ],
  }} />;
}

export function CoverageRace({ points, target, shockDate }: {
  points: readonly { date: string; split: number; tracker: number }[];
  target: number;
  shockDate: string;
}) {
  if (!points.length) return <p>No replay data available.</p>;
  return <Chart label="Rolling coverage of fixed and adaptive intervals" option={{
    legend: {},
    tooltip: { trigger: "axis" },
    xAxis: { type: "category", data: points.map(({ date }) => date) },
    yAxis: { type: "value", min: 0, max: 1 },
    series: [
      { name: "Adaptive", type: "line", color: colors.model, data: points.map(({ tracker }) => tracker),
        markLine: { symbol: "none", data: [{ name: "Target", yAxis: target }, ...(points.some(({ date }) => date === shockDate) ? [{ name: "Shock", xAxis: shockDate }] : [])] } },
      { name: "Fixed", type: "line", color: colors.baseline, data: points.map(({ split }) => split) },
    ],
  }} />;
}
