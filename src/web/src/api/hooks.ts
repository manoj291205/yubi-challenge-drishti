import { useEffect } from "react";
import { keepPreviousData, useMutation, useQuery } from "@tanstack/react-query";
import { applyConfig, checkQuote, get, getQuoteExamples, loadBatchSample, mode, previewConfig, rollbackConfig, valueBatch } from "./client";
import type { components } from "./types.gen";
import { applyConfigMeta, getState, recordResponseMeta, useAppState } from "../state/store";

export type Schema = components["schemas"];

export function useQuoteCheck() {
  return useMutation({ mutationFn: checkQuote, onSuccess: (quote) => recordResponseMeta(quote.meta) });
}

export function useQuoteExamples(isin: string) {
  return useQuery({
    queryKey: ["quote-examples", isin],
    queryFn: () => getQuoteExamples(isin),
    enabled: mode() === "fixtures",
  });
}

export function useConfigPreview() {
  return useMutation({ mutationFn: previewConfig, onSuccess: (preview) => recordResponseMeta(preview.meta) });
}

export function useConfigApply() {
  return useMutation({ mutationFn: applyConfig, onSuccess: (response, request) => {
    const alpha = request.changes["conformal.alpha"];
    applyConfigMeta(response.meta, response.previous_hash, typeof alpha === "number" ? alpha : getState().alpha);
  } });
}

export function useConfigRollback() {
  return useMutation({ mutationFn: rollbackConfig, onSuccess: (response) => {
    applyConfigMeta(response.meta, response.previous_hash, null);
  } });
}

export function useBatchValuation() {
  return useMutation({ mutationFn: valueBatch, onSuccess: (portfolio) => recordResponseMeta(portfolio.meta) });
}

export function useBatchSample() {
  return useMutation({ mutationFn: loadBatchSample });
}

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
      recordResponseMeta({ ...response.meta, ...(response.pipeline_seconds === undefined ? {} : { pipeline_seconds: response.pipeline_seconds }) });
    }
  }, [response, query.isPlaceholderData]);
  return query;
}
