import { useEffect } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { get } from "./client";
import type { components } from "./types.gen";
import { updateMeta, useAppState } from "../state/store";

export type Schema = components["schemas"];

export function useFixture<Key extends keyof Schema>(path: string | null, retain = true) {
  const { meta } = useAppState();
  const query = useQuery({
    queryKey: [path, meta.config_hash],
    queryFn: () => get<Schema[Key] & { meta: Schema["Meta"]; pipeline_seconds?: number }>(path ?? ""),
    enabled: path !== null,
    placeholderData: retain ? keepPreviousData : undefined,
    retry: false,
  });
  const response = query.data;
  useEffect(() => {
    if (response?.meta && !query.isPlaceholderData) {
      updateMeta({ ...response.meta, ...(response.pipeline_seconds === undefined ? {} : { pipeline_seconds: response.pipeline_seconds }) });
    }
  }, [response, query.isPlaceholderData]);
  return query;
}
