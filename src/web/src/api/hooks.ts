import { useEffect } from "react";
import { keepPreviousData, useMutation, useQuery } from "@tanstack/react-query";
import { applyConfig, checkQuote, get, getBondCatalog, getQuoteExamples, loadBatchSample, mode, previewConfig, rollbackConfig, valueBatch } from "./client";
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

export function useBondBandPreview(isin: string | undefined, date: string | undefined, before: number | undefined, after: number | undefined) {
  const { meta } = useAppState();
  return useQuery({
    queryKey: ["bond-band-preview", isin, date, before, after, meta.config_hash],
    enabled: mode() === "live" && Boolean(isin && date) && before !== undefined && after !== undefined && before !== after,
    retry: false,
    queryFn: async () => {
      async function readBand(alpha: number | undefined) {
        const params = new URLSearchParams({ date: date ?? "", alpha: String(alpha) });
        const valuation = await get<Schema["Valuation"]>(`/bonds/${isin}/valuation?${params}`);
        return valuation.band ? { band: valuation.band.clean_price, point: valuation.point.clean_price, tier: valuation.tier } : undefined;
      }
      return { before: await readBand(before), after: await readBand(after) };
    },
  });
}

export function useConfigApply() {
  return useMutation({ mutationFn: applyConfig, onSuccess: (response, request) => {
    const alpha = request.changes["conformal.alpha"];
    applyConfigMeta(response.meta, response.previous_hash, typeof alpha === "number" ? alpha : getState().alpha);
  } });
}

export function useConfigRollback() {
  return useMutation({ mutationFn: rollbackConfig, onSuccess: (response) => {
    applyConfigMeta(response.meta, response.previous_hash, null, "rollback");
  } });
}

export function useBatchValuation() {
  return useMutation({ mutationFn: valueBatch, onSuccess: (portfolio) => recordResponseMeta(portfolio.meta) });
}

export function useBatchSample() {
  return useMutation({ mutationFn: loadBatchSample });
}

export function useFixture<Key extends keyof Schema>(path: string | null, retain = true) {
  return useResponseQuery(path, () => get<Schema[Key] & { meta: Schema["Meta"]; pipeline_seconds?: number }>(path ?? ""), retain);
}

export function useBatchConfig(enabled: boolean) {
  const watchConfig = enabled && mode() === "live";
  return useResponseQuery(watchConfig ? "/config" : null, () => get<Schema["ConfigView"]>("/config", { cache: "no-store" }), false, watchConfig);
}

export function useCrisisRecoveryTolerance(enabled = true): number | null {
  const config = useFixture<"ConfigView">(enabled ? "/config" : null, false);
  const tolerance = config.data?.fields.find(({ key }) => key === "crisis.recovery_tol")?.value;
  if (typeof tolerance === "number" && tolerance >= 0 && tolerance < 1) return tolerance;
  // The frozen configuration fixture predates this field and uses the original recovery rule.
  return mode() === "fixtures" ? 0.02 : null;
}

export function useBondCatalog(sector?: string | null, isins?: readonly string[]) {
  const target = isins ? [...new Set(isins)].sort() : undefined;
  const key = sector === null || target?.length === 0 ? null : `bond-catalog:${sector ?? ""}:${target?.join(",") ?? ""}`;
  return useResponseQuery(key, () => getBondCatalog(sector ?? undefined, target), false);
}

function useResponseQuery<Response extends { meta: Schema["Meta"]; pipeline_seconds?: number }>(
  key: string | null, queryFn: () => Promise<Response>, retain: boolean, watchConfig = false,
) {
  const { meta } = useAppState();
  const query = useQuery({
    queryKey: [key, meta.config_hash],
    queryFn,
    enabled: key !== null,
    placeholderData: retain ? keepPreviousData : undefined,
    refetchOnMount: watchConfig ? "always" : undefined,
    refetchOnWindowFocus: watchConfig ? "always" : undefined,
    refetchInterval: watchConfig ? 5000 : undefined,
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
