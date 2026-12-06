import { Check, Flag } from "lucide-react";
import { useState } from "react";
import type { Schema } from "../api/hooks";
import { bp, count, decimal, pct, pValue } from "../lib/format";

type CoverageStat = Schema["CoverageStat"];
const coverageColumns = [
  ["group", "Rating · days since"], ["n", "n"], ["coverage", "Inside"],
  ["ci_low", "Likely range"], ["mean_width_bp", "Width"],
] as const;

export function CoverageTable({ cells }: { cells: readonly CoverageStat[] }) {
  const [showAll, setShowAll] = useState(false);
  const [sort, setSort] = useState<{ key: (typeof coverageColumns)[number][0]; direction: 1 | -1 }>({
    key: "coverage", direction: 1,
  });
  if (!cells.length) return <p>No results for these groups.</p>;
  const sorted = [...cells].sort((first, second) =>
    sort.direction * (sort.key === "group"
      ? first.group.localeCompare(second.group)
      : first[sort.key] - second[sort.key]));
  return <>
    <div className="table-scroll">
      <table className="data-table">
        <caption className="sr-only">Coverage by bond group</caption>
        <thead><tr>{coverageColumns.map(([key, label]) => (
          <th key={key} scope="col" aria-sort={sort.key === key ? sort.direction === 1 ? "ascending" : "descending" : undefined}>
            <button type="button" onClick={() => setSort({ key, direction: sort.key === key && sort.direction === 1 ? -1 : 1 })}>
              {label}{sort.key === key && <span aria-hidden="true">{sort.direction === 1 ? " ↑" : " ↓"}</span>}
            </button>
          </th>
        ))}<th scope="col">Status</th></tr></thead>
        <tbody>{(showAll ? sorted : sorted.slice(0, 7)).map((cell) => (
          <tr className={cell.within_target ? undefined : "warning-row"} key={cell.group}>
            <th scope="row">{cell.group.replace(" | ", " · ")}</th>
            <td><code>{count(cell.n)}</code></td>
            <td><code>{pct(cell.coverage)}</code></td>
            <td><code>{pct(cell.ci_low)} – {pct(cell.ci_high)}</code></td>
            <td><code>{bp(cell.mean_width_bp)}</code></td>
            <td><CoverageStatus good={cell.within_target} label={cell.within_target ? "Met" : "Below"} /></td>
          </tr>
        ))}</tbody>
      </table>
    </div>
    {cells.length > 7 && <button className="tertiary coverage-more" type="button" onClick={() => setShowAll(!showAll)}>
      {showAll ? "Show fewer groups" : `Show all ${count(cells.length)} groups →`}
    </button>}
  </>;
}

function CoverageStatus({ good, label }: { good: boolean; label: string }) {
  const Icon = good ? Check : Flag;
  return <span className={`status ${good ? "status-auto" : "status-below"}`}><Icon size={13} aria-hidden="true" />{label}</span>;
}

export const baselineNames = { B0: "last trade", B1: "rating tables", B2: "AMFI rulebook" };
const testLabels = {
  kupiec: { title: "Hit rate is right", name: "Kupiec", meaning: "Misses happen at the promised rate." },
  christoffersen_ind: { title: "Misses are random", name: "Christoffersen independence", meaning: "Misses don’t cluster in time." },
  christoffersen_cc: { title: "Coverage and independence", name: "Christoffersen conditional coverage", meaning: "Checks the hit rate and whether misses cluster." },
};

export function modelWins(test: Schema["TestResult"]): boolean {
  return test.reject_at_5pct && test.statistic < 0;
}

const baselineOf = { dm_vs_B0: "B0", dm_vs_B1: "B1", dm_vs_B2: "B2" } as const;

export function TestCard({ test, scores }: { test: Schema["TestResult"]; scores: readonly Schema["Score"][] }) {
  const baseline = baselineOf[test.name as keyof typeof baselineOf];
  const info = testLabels[test.name as keyof typeof testLabels];
  const model = scores.find(({ method }) => method === "model");
  const competitor = scores.find(({ method }) => method === baseline);
  const passed = baseline ? modelWins(test) : !test.reject_at_5pct;
  const meaning = baseline
    ? passed ? "" : test.reject_at_5pct && test.statistic > 0 ? "Baseline more accurate." : "No significant difference."
    : info?.meaning;
  return <article className="test-card">
    <strong>{baseline ? `Beats ${baselineNames[baseline]}` : info?.title ?? test.name}</strong>
    <CoverageStatus good={passed} label={passed ? "Pass" : "Fail"} />
    <p><code>{pValue(test.p_value)}</code> · {baseline ? "Diebold–Mariano" : info?.name}. {meaning}
      {model && competitor && <> Error <code>{decimal(model.mae_bp, 1, 1)} vs {decimal(competitor.mae_bp, 1, 1)} bp</code>.</>}
    </p>
  </article>;
}
