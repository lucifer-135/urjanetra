import * as Tabs from "@radix-ui/react-tabs";
import { useQuery } from "@tanstack/react-query";
import { useCallback, useState } from "react";
import { useSearchParams } from "react-router";
import { ApiError, apiGet, SERVER_UNREACHABLE } from "../api/client";
import { simQueryKey, useDecision, useSim, type DecisionInput } from "../api/queries";
import type { RecommendationDto, SimStatusDto } from "../api/types";
import { ROLE_NAMES, useRole } from "../app/role";
import { DecisionDialog } from "../components/DecisionDialog";
import { RecommendationDetail } from "../components/RecommendationDetail";
import { RecommendationRow } from "../components/RecommendationRow";
import { Toast } from "../components/Toast";
import { byTab, tabOf, TAB_NAMES, type ApprovalTab } from "../lib/recommendations";
import { Skeleton } from "../components/Skeleton";

const TABS: readonly ApprovalTab[] = ["waiting", "postponed", "decided"];
const TOASTS: Record<DecisionInput["decision"], string> = {
  approve: "Approved. The operator has been sent the instruction.",
  later: "Postponed. This will return at the start of the next shift.",
  reject: "Rejected. Your reason has been saved.",
};
const EMPTY_TABS: Record<ApprovalTab, string> = {
  waiting: "No decisions are waiting. New recommendations appear after each shift.",
  postponed: "Nothing is postponed.",
  decided: "No decisions have been made yet.",
};

export function ApprovalsPage() {
  const simQuery = useSim();
  const sim = simQuery.data;
  const list = useQuery({
    queryKey: simQueryKey(sim, "recommendations", "all"),
    enabled: sim !== undefined,
    queryFn: () => apiGet("/api/recommendations", { query: { as_of: sim?.now_ts } }),
  });

  const error = simQuery.error ?? list.error;
  if (error !== null) return <LoadError error={error} />;
  if (sim === undefined || list.data === undefined) {
    return (
      <div aria-busy="true" aria-label="Loading approvals" className="space-y-4">
        <Skeleton className="h-9 w-80 rounded-chip" />
        <Skeleton className="h-96 rounded-panel" />
      </div>
    );
  }
  return <Approvals sim={sim} recs={list.data} />;
}

function Approvals({ sim, recs }: { sim: SimStatusDto; recs: RecommendationDto[] }) {
  const { role } = useRole();
  const [params, setParams] = useSearchParams();
  const requested = recs.find((rec) => rec.id === Number(params.get("id")));
  const [tab, setTab] = useState<ApprovalTab>(
    requested === undefined ? "waiting" : tabOf(requested.status),
  );
  const shown = byTab(recs, tab);
  const decision = useDecision();
  const [rejecting, setRejecting] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const [justDecided, setJustDecided] = useState<number | null>(null);
  // A just-decided recommendation leaves this tab, but its detail stays open so the supervisor
  // sees the new status (DESIGN.md section 13).
  const selected =
    shown.find((rec) => rec.id === requested?.id) ??
    (requested !== undefined && requested.id === justDecided ? requested : shown.at(0));
  const clearToast = useCallback(() => setToast(null), []);

  function decide(recId: number, choice: DecisionInput["decision"], reason?: string) {
    decision.mutate(
      { recId, decision: choice, reason, name: ROLE_NAMES[role] },
      {
        onSuccess: () => {
          setRejecting(false);
          setParams({ id: String(recId) }, { replace: true });
          setJustDecided(recId);
          setToast(TOASTS[choice]);
        },
      },
    );
  }

  return (
    <div>
      <h1 className="mb-4 font-display text-[24px] leading-8 font-semibold md:text-[36px] md:leading-[44px]">
        Approvals
      </h1>
      <Tabs.Root
        value={tab}
        onValueChange={(value) => {
          const next = TABS.find((candidate) => candidate === value);
          if (next === undefined) return;
          setTab(next);
          setParams({}, { replace: true });
          decision.reset();
        }}
      >
        <Tabs.List
          aria-label="Recommendations by status"
          className="flex gap-1 border-b border-rule"
        >
          {TABS.map((name) => (
            <Tabs.Trigger
              key={name}
              value={name}
              className="-mb-px min-h-11 border-b-2 border-transparent px-3 py-2 font-medium text-lichen aria-selected:border-forest aria-selected:text-forest hover:text-forest"
            >
              {TAB_NAMES[name]} ({byTab(recs, name).length})
            </Tabs.Trigger>
          ))}
        </Tabs.List>
        {TABS.map((name) => (
          <Tabs.Content key={name} value={name} className="mt-4">
            {selected === undefined ? (
              <p className="max-w-[72ch] text-lichen">{EMPTY_TABS[name]}</p>
            ) : (
              <div className="grid gap-8 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
                {shown.length === 0 ? (
                  <p className="max-w-[72ch] text-lichen">{EMPTY_TABS[name]}</p>
                ) : (
                  <ul
                    aria-label={`${TAB_NAMES[name]} recommendations`}
                    className="border-b border-rule"
                  >
                    {shown.map((rec) => (
                      <li key={rec.id}>
                        <RecommendationRow
                          rec={rec}
                          selected={rec.id === selected.id}
                          onSelect={() => {
                            setParams({ id: String(rec.id) }, { replace: true });
                            setJustDecided(null);
                            decision.reset();
                          }}
                        />
                      </li>
                    ))}
                  </ul>
                )}
                <SelectedDetail
                  sim={sim}
                  recId={selected.id}
                  pending={decision.isPending}
                  error={decision.error === null ? null : messageOf(decision.error)}
                  justDecided={justDecided === selected.id}
                  onApprove={() => decide(selected.id, "approve")}
                  onLater={() => decide(selected.id, "later")}
                  onReject={() => setRejecting(true)}
                />
              </div>
            )}
          </Tabs.Content>
        ))}
      </Tabs.Root>
      {selected !== undefined && (
        <DecisionDialog
          open={rejecting}
          onOpenChange={setRejecting}
          title="Reject this recommendation?"
          reasonLabel="Why are you rejecting this recommendation? The reason is saved in the history."
          confirmLabel="Reject"
          pending={decision.isPending}
          onConfirm={(reason) => decide(selected.id, "reject", reason ?? undefined)}
        />
      )}
      <Toast message={toast} onDone={clearToast} />
    </div>
  );
}

type SelectedDetailProps = {
  sim: SimStatusDto;
  recId: number;
  pending: boolean;
  error: string | null;
  justDecided: boolean;
  onApprove: () => void;
  onLater: () => void;
  onReject: () => void;
};

function SelectedDetail({ sim, recId, ...decisionProps }: SelectedDetailProps) {
  const { role } = useRole();
  const detail = useQuery({
    queryKey: simQueryKey(sim, "recommendation", recId),
    queryFn: () =>
      apiGet("/api/recommendations/{rec_id}", {
        path: { rec_id: recId },
        query: { as_of: sim.now_ts },
      }),
  });
  if (detail.error !== null) return <LoadError error={detail.error} />;
  if (detail.data === undefined) {
    return (
      <div
        aria-busy="true"
        aria-label="Loading the recommendation"
        className="h-96 rounded-panel shimmer"
      />
    );
  }
  // Beside the list, the detail stays in view while the list scrolls. It is no taller than the
  // window above the demo dock, so a long detail scrolls on its own; it takes focus for that.
  return (
    <div
      tabIndex={0}
      role="region"
      aria-label="Selected recommendation"
      className="rounded-panel border border-rule bg-paper p-6 lg:sticky lg:top-4 lg:max-h-[calc(100vh-6rem)] lg:self-start lg:overflow-y-auto shadow-card"
    >
      <RecommendationDetail detail={detail.data} role={role} mode={sim.mode} {...decisionProps} />
    </div>
  );
}

function LoadError({ error }: { error: Error }) {
  return (
    <p
      role="alert"
      className="max-w-[72ch] rounded-panel border border-brick bg-paper p-4 text-brick"
    >
      {messageOf(error)}
    </p>
  );
}

function messageOf(error: Error): string {
  return error instanceof ApiError ? error.message : SERVER_UNREACHABLE;
}
