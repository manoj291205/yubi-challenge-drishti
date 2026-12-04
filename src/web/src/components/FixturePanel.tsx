import type { ReactNode } from "react";
import { ApiError } from "../api/client";
import { Button } from "./Button";
import { Skeleton } from "./Valuation";

export function FixturePanel({ title, pending, error, retry, children }: {
  title: string; pending: boolean; error: Error | null; retry: () => void; children?: ReactNode;
}) {
  return <>
    <h2 className="eyebrow">{title}</h2>
    {pending ? <Skeleton label={`Loading ${title.toLowerCase()}`} /> : error ? <div className="fixture-error" role="alert">
      <strong>Could not load {title.toLowerCase()}</strong>
      <code>{error instanceof ApiError ? error.code : "fixture_error"} · {error.message}</code>
      <Button onClick={retry}>Retry</Button>
    </div> : children}
  </>;
}
