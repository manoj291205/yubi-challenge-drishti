import { useSyncExternalStore } from "react";
import { mode } from "../api/client";

export type Meta = { config_hash: string; as_of: string; api_mode: "fixtures" | "live"; pipeline_seconds: number | null };
export type AppState = { meta: Meta; alpha: number | null; previousHash: string | null };

let state: AppState = {
  meta: { config_hash: "—", as_of: "—", api_mode: mode(), pipeline_seconds: null },
  alpha: null, previousHash: null,
};
const listeners = new Set<() => void>();

export function getState(): AppState { return state; }

export function updateMeta(meta: Partial<Meta>): void {
  if (Object.entries(meta).every(([key, value]) => state.meta[key as keyof Meta] === value)) return;
  state = { ...state, meta: { ...state.meta, ...meta } };
  listeners.forEach((listener) => listener());
}

export function recordResponseMeta(meta: Partial<Meta>): void {
  if (state.previousHash && meta.config_hash !== state.meta.config_hash) return;
  updateMeta(meta);
}

export function applyConfigMeta(meta: Pick<Meta, "config_hash" | "as_of">, previousHash: string, alpha: number | null): void {
  state = { ...state, meta: { ...state.meta, ...meta }, previousHash, alpha };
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
