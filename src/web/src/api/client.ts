import { applyFixtureConfig, fixture, lookupFixture, quoteExamples, recordedQuote, rollbackFixtureConfig } from "./fixtures";
import type { components } from "./types.gen";

type Schema = components["schemas"];

export type ApiMeta = { config_hash: string; as_of: string; pipeline_seconds?: number };

export class ApiError extends Error {
  readonly code: string;
  readonly status: number;
  readonly command?: string;

  constructor(code: string, message: string, status: number, command?: string) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
    this.command = command;
  }
}

function mode(): "fixtures" | "live" {
  return import.meta.env.VITE_API_MODE === "live" ? "live" : "fixtures";
}

async function readError(response: Response): Promise<ApiError> {
  const body = await response.json().catch(() => ({})) as Partial<Schema["Error"]>;
  const command = readCommand(body.detail);
  return new ApiError(body.code ?? "HTTP_ERROR", body.message ?? response.statusText, response.status,
    typeof command === "string" ? command : undefined);
}

function readCommand(detail: unknown): string | undefined {
  return detail !== null && typeof detail === "object" && "command" in detail &&
    typeof detail.command === "string" ? detail.command : undefined;
}

export async function get<T>(path: string, init?: RequestInit): Promise<T> {
  if (mode() === "fixtures") {
    const response = await lookupFixture(path);
    if (!response) throw new ApiError("not_found", "No sample response is available for this selection.", 404);
    return response as T;
  }
  const response = await fetch(`/v1${path}`, { ...init, headers: { Accept: "application/json", ...init?.headers } });
  if (!response.ok) throw await readError(response);
  return await response.json() as T;
}

export { mode };

export function getQuoteExamples(isin: string) {
  return mode() === "fixtures" ? quoteExamples(isin) : Promise.resolve([]);
}

export function post<Response>(path: string, request?: object) {
  return get<Response>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  });
}

export function checkQuote(request: components["schemas"]["QuoteCheckIn"]) {
  if (mode() === "fixtures") {
    return request.clean_price == null
      ? recordedQuote(request.isin, "yield", request.yield_pct ?? NaN)
      : recordedQuote(request.isin, "price", Number(request.clean_price));
  }
  return post<components["schemas"]["QuoteCheck"]>("/quotes/check", request);
}

export async function previewConfig(request: Schema["ConfigChange"]): Promise<Schema["ConfigPreview"]> {
  if (mode() === "live") return post("/config/preview", request);
  const config = await fixture<Schema["ConfigView"]>("config");
  const cold = config.fields.find(({ key, reload }) => reload === "cold" && Object.hasOwn(request.changes, key));
  if (cold) {
    const error = await fixture<Schema["Error"]>("error_cold_change");
    if (cold.key === "scenarios.ilfs.nbfc_mult" && request.changes[cold.key] === 3) {
      throw new ApiError(error.code, error.message, 409, readCommand(error.detail));
    }
    throw new ApiError("cold_change", cold.description, 409);
  }
  if (Object.keys(request.changes).length === 1 && request.changes["conformal.alpha"] === 0.05) {
    return fixture("config_preview");
  }
  throw new ApiError("no_sample_preview", "The recorded preview is available for 95% coverage.", 404);
}

export async function applyConfig(request: Schema["ConfigChange"]): Promise<Schema["ConfigApplied"]> {
  if (mode() === "live") return post("/config/apply", request);
  await previewConfig(request);
  return applyFixtureConfig();
}

export async function rollbackConfig(): Promise<Omit<Schema["ConfigApplied"], "elapsed_ms"> & { elapsed_ms: number | null }> {
  if (mode() === "live") return post("/config/rollback");
  const response = await rollbackFixtureConfig();
  if (response) return response;
  throw new ApiError("no_rollback", "There is no applied change to roll back.", 409);
}

export function loadBatchSample(): Promise<Schema["BatchRequest"]> {
  if (mode() === "fixtures") return fixture("batch_request");
  return get<Schema["BondList"]>("/bonds?limit=12").then(({ items }) => ({
    holdings: items.map(({ isin }) => ({ isin, face_inr: "1000000" })),
  }));
}

export async function valueBatch(request: Schema["BatchRequest"]): Promise<Schema["BatchResponse"]> {
  if (mode() === "live") return post("/valuations/batch", request);
  const sample = await fixture<Schema["BatchRequest"]>("batch_request");
  const keys = (holdings: Schema["Holding"][]) => holdings.map(({ isin, face_inr }) =>
    `${isin}:${face_inr.replace(/^0+(?=\d)/, "").replace(/(\.\d*?)0+$/, "$1").replace(/\.$/, "")}`).sort().join(",");
  if (request.date !== sample.date || (request.alpha ?? sample.alpha) !== sample.alpha ||
    keys(request.holdings) !== keys(sample.holdings)) {
    throw new ApiError("no_sample_portfolio", "Load the sample portfolio to see its recorded valuation.", 404);
  }
  return fixture("batch_response");
}
