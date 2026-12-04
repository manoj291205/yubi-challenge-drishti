import { lookupFixture, quoteExamples, recordedQuote } from "./fixtures";
import type { components } from "./types.gen";

export type ApiMeta = { config_hash: string; as_of: string; pipeline_seconds?: number };

export class ApiError extends Error {
  readonly code: string;
  readonly status: number;

  constructor(code: string, message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
  }
}

function mode(): "fixtures" | "live" {
  return import.meta.env.VITE_API_MODE === "live" ? "live" : "fixtures";
}

async function readError(response: Response): Promise<ApiError> {
  const body = await response.json().catch(() => ({})) as { code?: string; message?: string };
  return new ApiError(body.code ?? "HTTP_ERROR", body.message ?? response.statusText, response.status);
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

export function post<Response>(path: string, request: object) {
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
