import { useQuery } from "@tanstack/react-query";
import { apiGet } from "./client";
import type { SimStatusDto } from "./types";

// In Live mode the server moves the clock, so the dashboard asks for it every 5 seconds.
const LIVE_POLL_MS = 5_000;
// After an error the status is asked for again, so a server that was asleep is found once it
// wakes (DESIGN.md section 11).
const RETRY_AFTER_ERROR_MS = 10_000;

/** The simulation clock. Every other query is keyed on its `now_ts`. */
export function useSim() {
  return useQuery({
    queryKey: ["sim"],
    queryFn: () => apiGet("/api/sim"),
    refetchInterval: (query) => {
      if (query.state.status === "error") return RETRY_AFTER_ERROR_MS;
      return query.state.data?.mode === "live" ? LIVE_POLL_MS : false;
    },
  });
}

/** The plant's configuration. It does not change with the clock, so it is fetched once. */
export function usePlant() {
  return useQuery({
    queryKey: ["plant"],
    queryFn: () => apiGet("/api/plant"),
    staleTime: Infinity,
  });
}

/**
 * The query key for data shown as of the simulated time. Moving the clock changes `now_ts`,
 * which refetches every screen (ARCHITECTURE.md section 6.14).
 */
export function simQueryKey(sim: SimStatusDto | undefined, ...parts: readonly unknown[]) {
  return [...parts, { asOf: sim?.now_ts ?? null }] as const;
}
