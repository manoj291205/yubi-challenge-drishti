import { ApiError } from "../api/client";

export function isMissingCrisisReplay(error: Error | null): boolean {
  return error instanceof ApiError && error.status === 404 && error.code === "not_found";
}

export const noShock = {
  title: "No shock in this data.",
  body: "The replay needs a shock date inside the backtest; set scenarios.ilfs.start_date to a date in your data.",
};
