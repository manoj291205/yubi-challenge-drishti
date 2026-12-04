import { useSyncExternalStore } from "react";
import { mode } from "../api/client";

export type Meta = { config_hash: string; as_of: string; api_mode: "fixtures" | "live"; pipeline_seconds: number | null };
export type AppState = { meta: Meta; configOpen: boolean; alpha: number | null };

let state: AppState = { meta: { config_hash: "—", as_of: "—", api_mode: mode(), pipeline_seconds: null }, configOpen: false, alpha: null };
const listeners = new Set<() => void>();

export function getState(): AppState { return state; }

export function updateMeta(meta: Partial<Meta>): void {
  if (Object.entries(meta).every(([key, value]) => state.meta[key as keyof Meta] === value)) return;
  state = { ...state, meta: { ...state.meta, ...meta } };
  listeners.forEach((listener) => listener());
}

export function setConfigOpen(configOpen: boolean): void {
  state = { ...state, configOpen };
  listeners.forEach((listener) => listener());
}

export function useAppState(): AppState {
  return useSyncExternalStore((listener) => { listeners.add(listener); return () => listeners.delete(listener); }, getState, getState);
}
