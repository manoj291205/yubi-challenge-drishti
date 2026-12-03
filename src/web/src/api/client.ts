import { fixtureLoaders } from "./fixtures";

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
    const loader = fixtureLoaders[path];
    if (!loader) throw new ApiError("FIXTURE_UNAVAILABLE", `No fixture is registered for ${path}.`, 503);
    return await loader() as T;
  }
  const response = await fetch(`/v1${path}`, { ...init, headers: { Accept: "application/json", ...init?.headers } });
  if (!response.ok) throw await readError(response);
  return await response.json() as T;
}

export { mode };
