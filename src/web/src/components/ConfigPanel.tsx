import { ArrowRight, Clock, Lock, Zap } from "lucide-react";
import { Fragment, useEffect, useMemo, useState } from "react";
import { ApiError } from "../api/client";
import { type Schema, useBondBandPreview, useConfigApply, useConfigPreview, useConfigRollback, useFixture } from "../api/hooks";
import { autoShare, bp, clockTime, count, decimal, pct } from "../lib/format";
import { useAppState } from "../state/store";
import { Button } from "./Button";
import { FixturePanel } from "./FixturePanel";
import { lensAxis, RangeLens } from "./RangeLens";
import { ErrorPanel, TierBadge } from "./Valuation";

type Field = Schema["ConfigField"];
const alphaKey = "conformal.alpha";
const lotKey = "eligibility.min_lot_cr";
const names: Record<string, string> = {
  [alphaKey]: "Coverage promise", [lotKey]: "Smallest trade that counts",
  "conformal.min_cell": "Minimum calibration sample", "conformal.tracker.enabled": "Online quantile tracker",
  "conformal.tracker.eta_factor": "Tracker step size", "tiers.auto_bp": "Review if range wider than",
  "tiers.challenge_bp": "Challenge if range wider than", "flags.priced_like_min_grades": "Priced-like grade gap",
  "conformal.staleness_edges_days": "Staleness buckets", "eligibility.outlier_sd": "Outlier threshold",
  "scenarios.ilfs.nbfc_mult": "NBFC spread multiplier", "scenarios.ilfs.ramp_days": "Shock ramp length",
  "model.quantiles": "Model quantiles", seed: "Random seed",
};

function ConfigFailure({ error, retry }: { error: Error; retry: () => void }) {
  return <>
    <ErrorPanel code={error instanceof ApiError ? error.code : "config_error"} message={error.message} onRetry={retry} />
    {error instanceof ApiError && error.command && <code className="config-command">{error.command}</code>}
  </>;
}

type BondBandPreview = NonNullable<ReturnType<typeof useBondBandPreview>["data"]>;

function ConfigDiff({ preview, bands }: { preview: Schema["ConfigPreview"]; bands?: BondBandPreview }) {
  const rows = [
    ["Trades inside range", pct(preview.coverage_before), pct(preview.coverage_after)],
    ["Typical range width", bp(preview.width_bp_before), bp(preview.width_bp_after)],
    ["Auto-approved bonds", autoShare(preview.tier_counts_before), autoShare(preview.tier_counts_after)],
  ];
  const comparison = bands?.before && bands.after ? [["Before", bands.before], ["After", bands.after]] as const : null;
  const axis = comparison ? lensAxis(comparison.flatMap(([, value]) => [value.point, ...value.band])) : undefined;
  return <>
    <dl className="config-diff">{rows.map(([label, before, after]) => <div key={label}>
      <dt>{label}</dt><dd><code>{before}</code><ArrowRight size={12} aria-label="to" /><strong><code>{after}</code></strong></dd>
    </div>)}</dl>
    {comparison && <div role="group" aria-label="This bond’s range">
      <p className="caption">This bond’s range</p>
      <div className="config-range-lenses">
        {comparison.map(([label, value]) => <div key={label}>
          <span className="caption">{label}</span> <TierBadge tier={value.tier} size="sm" />
          <RangeLens label={`${label} price range`} band={value.band} point={value.point} tone={value.tier} axis={axis} size="inline" />
        </div>)}
      </div>
    </div>}
  </>;
}

function FieldRow({ field, value, onEdit }: { field: Field; value: string; onEdit: (value: string) => void }) {
  const numeric = field.type === "integer" || field.type === "number";
  const locked = field.reload === "cold";
  const coveragePercent = field.key === alphaKey;
  const visibleValue = coveragePercent && value !== "" ? decimal((1 - Number(value)) * 100, 2) : value;
  const minimum = coveragePercent && field.max != null ? (1 - field.max) * 100 : field.min ?? undefined;
  const maximum = coveragePercent && field.min != null ? (1 - field.min) * 100 : field.max ?? undefined;
  return <div className="setting-row">
    <div>
      <label htmlFor={field.key}>{names[field.key] ?? field.key} {locked && <Lock size={12} aria-label="Locked" />}</label>
      <span id={`${field.key}-hint`}>{coveragePercent ? "Share of real trades the interval aims to cover (%)." : field.description}</span>
    </div>
    {field.type === "boolean"
      ? <input id={field.key} aria-describedby={`${field.key}-hint`} type="checkbox" checked={value === "true"}
          disabled={locked} onChange={(event) => onEdit(String(event.target.checked))} />
      : <input id={field.key} aria-describedby={`${field.key}-hint`} className="setting-value" type={numeric ? "number" : "text"}
          disabled={locked} min={minimum} max={maximum} step={field.type === "integer" ? 1 : "any"}
          value={visibleValue} onChange={(event) => {
            const entered = event.target.value;
            onEdit(coveragePercent && entered !== "" ? String((100 - Number(entered)) / 100) : entered);
          }} />}
  </div>;
}

function configValue(field: Field): string {
  return typeof field.value === "string" ? field.value : JSON.stringify(field.value) ?? "";
}

function overrideCommand(field: Field, configuredValue: unknown = field.value): string {
  const key = field.key.replaceAll(".", "__");
  const value = typeof configuredValue === "string" ? configuredValue : JSON.stringify(configuredValue) ?? "null";
  // Make substitutes the assignment into its recipe, which a second shell parses.
  const recipeValue = `'${value.replaceAll("'", "'\\''").replaceAll("$", () => "$$")}'`;
  const argument = /^[A-Za-z0-9._/-]+$/.test(value) ? value
    : `"${recipeValue.replace(/[\\"$`]/g, (character) => "\\" + character)}"`;
  return `make run YUBI__${key}=${argument}`;
}

function parseChanges(fields: readonly Field[], draft: Record<string, string>) {
  const changes: Schema["ConfigChange"]["changes"] = {};
  const errors: string[] = [];
  for (const field of fields) {
    const raw = draft[field.key];
    if (raw === undefined || raw === configValue(field) || field.reload === "cold") continue;
    try {
      let value: unknown = raw;
      if (field.type === "number" || field.type === "integer") {
        const numeric = raw.trim() ? Number(raw) : NaN;
        if (!Number.isFinite(numeric) || (field.type === "integer" && !Number.isInteger(numeric)) ||
          (field.min != null && numeric < field.min) || (field.max != null && numeric > field.max)) throw new Error();
        value = numeric;
      } else if (field.type === "boolean") value = raw === "true";
      else if (field.type === "array") {
        const entries: unknown = JSON.parse(raw);
        if (!Array.isArray(entries) || entries.some((entry) => typeof entry !== "number" || !Number.isFinite(entry))) throw new Error();
        value = entries;
      }
      if (JSON.stringify(value) !== JSON.stringify(field.value)) changes[field.key] = value;
    } catch {
      errors.push(`Enter an allowed value for ${names[field.key] ?? field.key}.`);
    }
  }
  return { changes, errors };
}

type PanelProps = {
  initialAlpha?: number; bond?: { isin: string; date: string }; onClose: () => void; onCompleted: (message: string) => void;
};

function ConfigSettings({ config, initialAlpha, bond, onClose, onCompleted }: PanelProps & { config: Schema["ConfigView"] }) {
  const { meta } = useAppState();
  const history = useFixture<"ConfigHistory">("/config/history");
  const preview = useConfigPreview();
  const apply = useConfigApply();
  const rollback = useConfigRollback();
  const [draft, setDraft] = useState<Record<string, string>>((): Record<string, string> =>
    initialAlpha === undefined ? {} : { [alphaKey]: String(initialAlpha) });
  const [older, setOlder] = useState(false);
  const [allInstant, setAllInstant] = useState(false);
  const [quickOpen, setQuickOpen] = useState(false);
  const [coldOpen, setColdOpen] = useState(false);
  const [coldLotDraft, setColdLotDraft] = useState<number>();
  const { changes, errors } = useMemo(() => parseChanges(config.fields, draft), [config.fields, draft]);
  const changed = Object.keys(changes).length > 0;
  const currentPreview = JSON.stringify(preview.variables?.changes) === JSON.stringify(changes);
  const diff = currentPreview && !errors.length ? preview.data : undefined;
  const approved = diff?.meta.config_hash === meta.config_hash;
  const busy = apply.isPending || rollback.isPending;
  const runPreview = preview.mutate;
  const instant = config.fields.filter(({ reload }) => reload === "hot");
  const quick = config.fields.filter(({ reload }) => reload === "warm");
  const cold = config.fields.filter(({ reload }) => reload === "cold");
  const lot = config.fields.find(({ key }) => key === lotKey);
  const coverage = instant.find(({ key }) => key === alphaKey);
  const beforeAlpha = typeof coverage?.value === "number" ? coverage.value : undefined;
  const coveragePresetSelected = Number(draft[alphaKey]) === 0.05;
  const nextAlpha = diff && typeof changes[alphaKey] === "number" ? changes[alphaKey] : undefined;
  const bands = useBondBandPreview(bond?.isin, bond?.date, beforeAlpha, nextAlpha);
  const ordered = [...(history.data?.entries ?? [])].sort((a, b) => b.ts.localeCompare(a.ts));
  const canRollback = ordered[0]?.action === "apply" && ordered[0].config_hash === meta.config_hash;

  useEffect(() => {
    if (!changed || errors.length > 0) return;
    const timer = window.setTimeout(() => runPreview({ changes }), 250);
    return () => window.clearTimeout(timer);
  }, [changed, changes, errors.length, runPreview]);

  function applyChanges() {
    if (!approved || busy) return;
    apply.mutate({ changes }, { onSuccess: (response) =>
      onCompleted(`Applied in ${decimal(response.elapsed_ms)} ms · ${response.meta.config_hash}`) });
  }
  function rollBackChange() {
    rollback.mutate(undefined, { onSuccess: (response) =>
      onCompleted(`Rolled back to ${response.meta.config_hash}${response.elapsed_ms === null ? "" : ` in ${decimal(response.elapsed_ms)} ms`}`) });
  }
  function setting(field: Field) {
    return <FieldRow key={field.key} field={field} value={draft[field.key] ?? configValue(field)} onEdit={(value) => {
      setDraft((values) => ({ ...values, [field.key]: value }));
      apply.reset();
    }} />;
  }
  return <>
    <div className="config-scroll">
      <fieldset className="config-presets" disabled={busy} data-tour="config-preset">
        <legend className="eyebrow">Judge presets</legend>
        <div className="presets">
          <Button variant={coveragePresetSelected ? "primary" : "outline"} aria-pressed={coveragePresetSelected}
            disabled={!coverage} onClick={() => setDraft({ [alphaKey]: "0.05" })}>95% coverage</Button>
          <Button disabled aria-describedby="aa-preset-reason">AA bonds only</Button>
          <Button disabled={typeof lot?.value !== "number"} onClick={() => {
            if (typeof lot?.value === "number") {
              const lower = Math.max(lot.min ?? 0, lot.value / 2);
              if (lot.reload === "cold") {
                setDraft({});
                setColdLotDraft(lower);
                setColdOpen(true);
              } else {
                setDraft({ [lotKey]: String(lower) });
                if (lot.reload === "warm") setQuickOpen(true);
              }
            }
          }}>Lower lot size</Button>
        </div>
        <p className="caption" id="aa-preset-reason">This configuration has no AA-only rating filter.</p>
      </fieldset>
      <section className="config-field-group">
        <div className="drawer-section-heading"><h3 className="eyebrow"><Zap size={13} aria-hidden="true" /> Instant</h3>
          <span className="caption">Applies without a rerun</span></div>
        {coverage && <>
          <p className="coverage-current caption">Current promise <code>{typeof coverage.value === "number" ? pct(1 - coverage.value) : "—"}</code></p>
          {setting(coverage)}
        </>}
        <Button variant="quiet" aria-expanded={allInstant} onClick={() => setAllInstant(!allInstant)}>
          {allInstant ? "Show fewer instant settings" : "More instant settings"}
        </Button>
        {allInstant && instant.filter(({ key }) => key !== alphaKey).map(setting)}
      </section>
      <details className="config-field-group" open={quickOpen} onToggle={(event) => setQuickOpen(event.currentTarget.open)}>
        <summary><span className="eyebrow"><Clock size={13} aria-hidden="true" /> Quick</span> <span className="caption">{count(quick.length)} settings</span></summary>
        {quick.map(setting)}
      </details>
      <details className="config-field-group" open={coldOpen} onToggle={(event) => setColdOpen(event.currentTarget.open)}>
        <summary><span className="eyebrow"><Lock size={13} aria-hidden="true" /> Needs full rerun</span> <span className="caption">{count(cold.length)} locked</span></summary>
        {cold.length > 0 && <p className="caption">Run this in a terminal with the desired value.</p>}
        {cold.map((field) => {
          const command = overrideCommand(field, field.key === lotKey ? coldLotDraft : undefined);
          return <Fragment key={field.key}>
            {setting(field)}
            <div className="config-command">
              <code>{command}</code>
              <Button variant="quiet" aria-label={`Copy command for ${names[field.key] ?? field.key}`}
                onClick={() => void navigator.clipboard.writeText(command)}>Copy command</Button>
            </div>
          </Fragment>;
        })}
        <p className="caption">These fields affect the training data or model and require a full rerun.</p>
      </details>
      <section className="config-preview-box" data-tour="config-preview">
        <div className="drawer-section-heading"><h3 className="eyebrow">What will change</h3><span className="caption">Preview, not applied</span></div>
        {errors.map((message) => <p key={message} role="alert">{message}</p>)}
        {currentPreview && preview.isPending && <FixturePanel title="Config preview" pending error={null} retry={() => runPreview({ changes })} />}
        {currentPreview && preview.error && !errors.length && <ConfigFailure error={preview.error} retry={() => runPreview({ changes })} />}
        {diff ? <ConfigDiff preview={diff} bands={bands.data} /> : !changed && !errors.length && <p className="caption">
          {coveragePresetSelected && beforeAlpha === 0.05 ? "95% coverage is already active." : "Choose a preset or edit a setting to preview its effect."}
        </p>}
        {apply.error && <ConfigFailure error={apply.error} retry={applyChanges} />}
      </section>
      <section aria-label="Config history">
        <div className="drawer-section-heading"><h3 className="eyebrow">History</h3>
          {ordered.length > 1 && <Button variant="quiet" aria-expanded={older} onClick={() => setOlder(!older)}>{older ? "Fewer" : "Older"}</Button>}
        </div>
        {history.isPending || history.error
          ? <FixturePanel title="Config history" pending={history.isPending} error={history.error} retry={() => void history.refetch()} />
          : ordered.length ? <ul className="config-history">{(older ? ordered : ordered.slice(0, 1)).map((entry) => (
            <li key={entry.ts}>
              <code>{entry.config_hash}</code>
              <span>{entry.action === "initial" ? "Initial config" : entry.action === "apply" ? "Settings applied" : "Rolled back"}</span>
              {entry.config_hash === meta.config_hash && entry === ordered[0] && <span className="config-live">Live</span>}
              <code>{clockTime(entry.ts)}</code>
            </li>
          ))}</ul> : <p className="caption">No config changes have been recorded.</p>}
        {canRollback && <Button disabled={busy} onClick={rollBackChange}>Roll back latest change</Button>}
        {rollback.error && <ConfigFailure error={rollback.error} retry={rollBackChange} />}
      </section>
    </div>
    <footer className="config-footer">
      <Button variant="quiet" disabled={busy} onClick={() => { setDraft({}); setColdLotDraft(undefined); preview.reset(); apply.reset(); }}>Reset</Button>
      <span className="caption">Esc to close</span>
      {changed ? <Button variant="primary" onClick={applyChanges} disabled={!approved || busy}>Apply to all pages</Button>
        : <Button onClick={onClose}>Close</Button>}
    </footer>
  </>;
}

export function ConfigPanel({ onClose, ...settings }: PanelProps) {
  const config = useFixture<"ConfigView">("/config");
  const { meta } = useAppState();
  return <section className="config-panel-content" data-tour="config">
    <header className="config-heading">
      <div><p className="eyebrow">Live config</p><span className="sample-tag">Live <code>{meta.config_hash}</code></span></div>
      <h2>Change a setting and watch the page update</h2>
    </header>
    {config.data?.fields.length
      ? <ConfigSettings config={config.data} onClose={onClose} {...settings} />
      : <div className="config-scroll"><FixturePanel title="Live settings" pending={config.isPending} error={config.error}
        retry={() => void config.refetch()}><p>No editable settings are available.</p><Button onClick={onClose}>Close</Button></FixturePanel></div>}
  </section>;
}
