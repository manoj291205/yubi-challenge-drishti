import { useSyncExternalStore } from "react";
import { mode } from "../api/client";

export type Meta = { config_hash: string; as_of: string; api_mode: "fixtures" | "live"; pipeline_seconds: number | null };
type ConfigChange = { action: "apply" | "rollback"; hash: string; previousHash: string };
export type AppState = { meta: Meta; alpha: number | null; configChange: ConfigChange | null };

let state: AppState = {
  meta: { config_hash: "—", as_of: "—", api_mode: mode(), pipeline_seconds: null },
  alpha: null, configChange: null,
};
const listeners = new Set<() => void>();

export function getState(): AppState { return state; }

export function updateMeta(meta: Partial<Meta>): void {
  if (Object.entries(meta).every(([key, value]) => state.meta[key as keyof Meta] === value)) return;
  state = { ...state, meta: { ...state.meta, ...meta } };
  listeners.forEach((listener) => listener());
}

export function recordResponseMeta(meta: Partial<Meta>): void {
  if (state.configChange?.previousHash && meta.config_hash === state.configChange.previousHash) return;
  updateMeta(meta);
}

export function applyConfigMeta(meta: Pick<Meta, "config_hash" | "as_of">, previousHash: string, alpha: number | null,
  action: ConfigChange["action"] = "apply",
): void {
  const configChange = previousHash ? { action, hash: meta.config_hash, previousHash } : null;
  state = { ...state, meta: { ...state.meta, ...meta }, configChange, alpha };
  listeners.forEach((listener) => listener());
}

export function setAlpha(alpha: number | null): void {
  if (state.alpha === alpha) return;
  state = { ...state, alpha };
  listeners.forEach((listener) => listener());
}

export function useAppState(): AppState {
  return useSyncExternalStore((listener) => { listeners.add(listener); return () => listeners.delete(listener); }, getState, getState);
}
