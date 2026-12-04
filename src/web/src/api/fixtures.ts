import type { components } from "./types.gen";

type Schema = components["schemas"];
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
  const result = examples.find(({ quote, verdict }) => verdict === "no_band" ||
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
    return valuations.find(({ bond }) => bond.isin === bondPath[1]);
  }
  const routes: Record<string, string> = {
    "/market/overview": "market_overview",
    "/model/info": "model_info",
    "/health": "health",
    "/calibration/summary": "calibration_summary",
    "/crisis/replay": "crisis_replay",
    "/config": "config",
  };
  const name = routes[pathname];
  return name ? fixture(name) : undefined;
}
