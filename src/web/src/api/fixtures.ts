import type { components } from "./types.gen";

type Schema = components["schemas"];
type ConfigPhase = "initial" | "apply" | "rollback";
let configPhase: ConfigPhase = "initial";

export async function fixtureConfigHistory() {
  const history = await fixture<Schema["ConfigHistory"]>("config_history");
  const through = history.entries.findIndex(({ action }) => action === configPhase);
  const entries = through < 0 ? [] : history.entries.slice(0, through + 1);
  const hash = entries.at(-1)?.config_hash;
  return { ...history, entries, meta: { ...history.meta, config_hash: hash ?? history.meta.config_hash } };
}

export async function fixtureConfigView() {
  const view = await fixture<Schema["ConfigView"]>("config");
  if (configPhase !== "apply") return view;
  const history = await fixtureConfigHistory();
  const changes = history.entries.at(-1)?.changes ?? {};
  return { meta: history.meta, fields: view.fields.map((field) =>
    Object.hasOwn(changes, field.key) ? { ...field, value: changes[field.key] } : field) };
}

export async function applyFixtureConfig() {
  const applied = await fixture<Schema["ConfigApplied"]>("config_applied");
  configPhase = "apply";
  return applied;
}

export async function rollbackFixtureConfig() {
  if (configPhase !== "apply") return null;
  const history = await fixture<Schema["ConfigHistory"]>("config_history");
  const applied = history.entries.find(({ action }) => action === "apply");
  const rollback = history.entries.find(({ action }) => action === "rollback");
  if (!applied || !rollback) return null;
  configPhase = "rollback";
  return {
    meta: { ...history.meta, config_hash: rollback.config_hash },
    previous_hash: applied.config_hash,
    elapsed_ms: null,
  };
}
export const quoteFixtureNames = ["quote_check_rich", "quote_check_inside", "quote_check_cheap", "quote_check_no_band"] as const;
const files = import.meta.glob("@fixtures/*.json", { import: "default" });

export function fixture<T>(name: string): Promise<T> {
  const load = Object.entries(files).find(([path]) => path.endsWith(`/${name}.json`))?.[1];
  if (!load) return Promise.reject(new Error(`Missing fixture: ${name}`));
  return load() as Promise<T>;
}

export async function quoteExamples(isin: string) {
  const examples = await Promise.all(quoteFixtureNames.map((name) => fixture<Schema["QuoteCheck"]>(name)));
  return examples.filter((example) => example.isin === isin);
}

export async function recordedQuote(isin: string, mode: "price" | "yield", amount: number) {
  const examples = await quoteExamples(isin);
  const result = examples.find(({ quote }) =>
    (mode === "price" && quote.input === "clean_price" && Number(quote.clean_price) === amount) ||
    (mode === "yield" && quote.input === "yield_pct" && quote.yield_pct === amount));
  if (!result) throw new Error("There is no recorded fixture for this quote. Try a sample quote.");
  return result;
}

const valuationNames = ["valuation_liquid_aaa", "valuation_stale_bbb_nbfc", "valuation_insufficient"];
const ratingBuckets: Record<string, readonly string[]> = {
  AAA: ["AAA"],
  AA: ["AA+", "AA", "AA-"],
  A: ["A+", "A", "A-"],
  "BBB+ and below": ["BBB+", "BBB", "BBB-", "BB", "B", "C", "D"],
};

export async function lookupFixture(path: string): Promise<unknown> {
  const { pathname, searchParams } = new URL(path, "http://fixture.local");
  if (pathname === "/config") return fixtureConfigView();
  if (pathname === "/config/history") return fixtureConfigHistory();
  if (pathname === "/market/overview") {
    const overview = await fixture<Schema["MarketOverview"]>("market_overview");
    const date = searchParams.get("date");
    return !date || date === overview.meta.as_of ? overview : undefined;
  }
  if (pathname === "/calibration/summary") {
    const summary = await fixture<Schema["CalibrationSummary"]>("calibration_summary");
    const alpha = searchParams.get("alpha");
    return alpha === null || Number(alpha) === summary.alpha ? summary : undefined;
  }
  if (pathname === "/bonds") {
    const listing = await fixture<Schema["BondList"]>("bonds_list");
    const term = searchParams.get("q")?.trim().toLowerCase();
    const sector = searchParams.get("sector");
    const rating = searchParams.get("rating");
    const matches = listing.items.filter((bond) =>
      (!term || `${bond.isin} ${bond.issuer}`.toLowerCase().includes(term)) &&
      (!sector || bond.sector === sector) &&
      (!rating || (ratingBuckets[rating] ?? [rating]).includes(bond.rating)),
    );
    return { ...listing, items: matches.slice(0, Number(searchParams.get("limit") ?? matches.length)), total: matches.length };
  }
  const bondPath = /^\/bonds\/([^/]+)\/(valuation|history)$/.exec(pathname);
  if (bondPath) {
    if (bondPath[2] === "history") {
      const history = await fixture<Schema["BondHistory"]>("bond_history");
      return history.isin === bondPath[1] ? history : undefined;
    }
    const valuations = await Promise.all(valuationNames.map((name) => fixture<Schema["Valuation"]>(name)));
    const alpha = searchParams.get("alpha");
    const recordedConfig = await fixture<Schema["ConfigView"]>("config");
    const recordedAlpha = recordedConfig.fields.find(({ key }) => key === "conformal.alpha")?.value;
    return valuations.find(({ bond, meta }) => bond.isin === bondPath[1] &&
      (!alpha || Number(alpha) === recordedAlpha) &&
      (!searchParams.get("date") || searchParams.get("date") === meta.as_of));
  }
  const routes: Record<string, string> = {
    "/model/info": "model_info",
    "/health": "health",
    "/crisis/replay": "crisis_replay",
  };
  const name = routes[pathname];
  return name ? fixture(name) : undefined;
}
