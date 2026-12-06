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

function set(next: AppState): void {
  state = next;
  listeners.forEach((listener) => listener());
}

export function getState(): AppState { return state; }

export function updateMeta(meta: Partial<Meta>): void {
  if (Object.entries(meta).every(([key, value]) => state.meta[key as keyof Meta] === value)) return;
  set({ ...state, meta: { ...state.meta, ...meta } });
}

export function recordResponseMeta(meta: Partial<Meta>): void {
  if (state.configChange?.previousHash && meta.config_hash === state.configChange.previousHash) return;
  updateMeta(meta);
}

export function applyConfigMeta(meta: Pick<Meta, "config_hash" | "as_of">, previousHash: string, alpha: number | null,
  action: ConfigChange["action"] = "apply",
): void {
  const configChange = previousHash ? { action, hash: meta.config_hash, previousHash } : null;
  set({ ...state, meta: { ...state.meta, ...meta }, configChange, alpha });
}

export function setAlpha(alpha: number | null): void {
  if (state.alpha === alpha) return;
  set({ ...state, alpha });
}

export function useAppState(): AppState {
  return useSyncExternalStore((listener) => { listeners.add(listener); return () => listeners.delete(listener); }, getState, getState);
}
