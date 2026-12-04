import type { ReactNode } from "react";
import { ApiError } from "../api/client";
import { ErrorPanel, Skeleton } from "./Valuation";

export function FixturePanel({ title, pending, error, retry, children, large }: {
  title: string; pending: boolean; error: Error | null; retry: () => void; children?: ReactNode; large?: boolean;
}) {
  return <>
    <h2 className="eyebrow">{title}</h2>
    {pending ? <Skeleton label={`Loading ${title.toLowerCase()}`} large={large} /> : error ? <ErrorPanel
      title={`Could not load ${title.toLowerCase()}`}
      code={error instanceof ApiError ? error.code : "fixture_error"}
      message={error.message}
      onRetry={retry}
    /> : children}
  </>;
}
