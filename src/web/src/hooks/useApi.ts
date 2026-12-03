import { useCallback, useEffect, useState } from "react";
import { get, type ApiMeta } from "../api/client";
import { updateMeta } from "../state/store";

type ApiState<T> = { data: T | undefined; error: Error | undefined; loading: boolean; refetch: () => void };

export function useApi<T>(key: string, path: string, configHash: string): ApiState<T> {
  const [state, setState] = useState<Omit<ApiState<T>, "refetch">>({ data: undefined, error: undefined, loading: true });
  const [revision, setRevision] = useState(0);
  const refetch = useCallback(() => setRevision((value) => value + 1), []);
  useEffect(() => {
    let active = true;
    setState((current) => ({ ...current, loading: current.data === undefined, error: undefined }));
    void get<T & ApiMeta>(path).then((response) => {
      if (!active) return;
      updateMeta({ config_hash: response.config_hash, as_of: response.as_of, pipeline_seconds: response.pipeline_seconds ?? null });
      setState({ data: response, error: undefined, loading: false });
    }).catch((error: unknown) => {
      if (active) setState((current) => ({ ...current, error: error instanceof Error ? error : new Error("Request failed"), loading: false }));
    });
    return () => { active = false; };
  }, [configHash, key, path, revision]);
  return { ...state, refetch };
}
