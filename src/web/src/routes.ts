export const routes = ["/", "/bond", "/calibration", "/crisis", "/batch"] as const;
export type Route = (typeof routes)[number];

export function resolveRoute(pathname: string): Route | null {
  if (/^\/bond\/[A-Z0-9]{12}\/?$/i.test(pathname)) return "/bond";
  const normalized = pathname.replace(/\/$/, "") || "/";
  return routes.find((route) => route === normalized) ?? null;
}

export function normalizeIsin(value: string): string | null {
  const isin = value.trim().toUpperCase();
  return /^[A-Z0-9]{12}$/.test(isin) ? isin : null;
}
