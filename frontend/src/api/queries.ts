import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiGet, apiPost } from "./client";
import type { AlertReplyRequestDto, DecisionRequestDto, SimStatusDto } from "./types";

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

/**
 * The query key as of the simulated time, and placeholder data for while the clock moves. Play
 * and +1 day move the clock every hour, so the screens keep the last answer until the next one
 * arrives instead of falling back to loading placeholders each hour. An answer for other parts
 * (another range, machine or recommendation) is never shown in place of the one asked for.
 */
export function clockQuery(sim: SimStatusDto | undefined, ...parts: readonly unknown[]) {
  return {
    queryKey: simQueryKey(sim, ...parts),
    placeholderData: <T>(
      previous: T | undefined,
      previousQuery?: { queryKey: readonly unknown[] },
    ) =>
      previousQuery !== undefined && sameParts(previousQuery.queryKey.slice(0, -1), parts)
        ? previous
        : undefined,
  };
}

function sameParts(left: readonly unknown[], right: readonly unknown[]): boolean {
  return left.length === right.length && left.every((part, index) => Object.is(part, right[index]));
}

export type DecisionInput = {
  recId: number;
  decision: DecisionRequestDto["decision"];
  reason?: string;
  name: string;
};

// A decision changes statuses, alerts, a melting plan's status and, once in effect, the KPIs.
const CHANGED_BY_A_DECISION = [
  "recommendations",
  "recommendation",
  "kpis",
  "alerts",
  "schedule",
] as const;

/** The supervisor's decision on a recommendation (Live mode only, server side). */
export function useDecision() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ recId, decision, reason, name }: DecisionInput) =>
      apiPost(
        "/api/recommendations/{rec_id}/decision",
        reason === undefined ? { decision, name } : { decision, reason, name },
        { path: { rec_id: recId } },
      ),
    onSuccess: () =>
      Promise.all(
        CHANGED_BY_A_DECISION.map((key) => client.invalidateQueries({ queryKey: [key] })),
      ),
  });
}

export type ReplyInput = {
  alertId: number;
  code: AlertReplyRequestDto["code"];
  reason?: string;
};

/**
 * A numbered reply to an alert, as if sent from the phone (Live mode only, server side). The
 * server applies it through the decision path, so it changes what a decision changes.
 */
export function useAlertReply() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ alertId, code, reason }: ReplyInput) =>
      apiPost("/api/alerts/{alert_id}/reply", reason === undefined ? { code } : { code, reason }, {
        path: { alert_id: alertId },
      }),
    onSuccess: () =>
      Promise.all(
        CHANGED_BY_A_DECISION.map((key) => client.invalidateQueries({ queryKey: [key] })),
      ),
  });
}

export type SimMove =
  | { kind: "seek"; day: number }
  | { kind: "step"; minutes: number }
  | { kind: "live" }
  | { kind: "reset" };

function moveSim(move: SimMove) {
  switch (move.kind) {
    case "seek":
      return apiPost("/api/sim/seek", { day: move.day });
    case "step":
      return apiPost("/api/sim/step", { minutes: move.minutes });
    case "live":
      return apiPost("/api/sim/mode", { mode: "live" });
    case "reset":
      return apiPost("/api/sim/reset", undefined);
  }
}

/** Moves the simulation clock from the demo dock. Every data query follows the new clock. */
export function useSimControl() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: moveSim,
    onSuccess: async (status, move) => {
      client.setQueryData(["sim"], status);
      // A reset replaces the Live-mode history, possibly at the same clock time, so the clock in
      // the query keys alone would keep the old data on screen.
      if (move.kind === "reset") {
        await client.invalidateQueries({
          predicate: (query) => query.queryKey[0] !== "sim" && query.queryKey[0] !== "plant",
        });
      }
    },
  });
}
