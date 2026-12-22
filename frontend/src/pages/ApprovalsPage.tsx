import * as Tabs from "@radix-ui/react-tabs";
import { useQuery } from "@tanstack/react-query";
import { useCallback, useRef, useState, type Ref } from "react";
import { useSearchParams } from "react-router";
import { ApiError, apiGet, SERVER_UNREACHABLE } from "../api/client";
import { clockQuery, useDecision, useSim, type DecisionInput } from "../api/queries";
import type { RecommendationDto, SimStatusDto } from "../api/types";
import { ROLE_NAMES, useRole } from "../app/role";
import { DecisionDialog } from "../components/DecisionDialog";
import { LoadError } from "../components/LoadError";
import { PageHeader } from "../components/PageHeader";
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

const COLUMNS = "grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]";

export function ApprovalsPage() {
  const simQuery = useSim();
  const sim = simQuery.data;
  const list = useQuery({
    ...clockQuery(sim, "recommendations", "all"),
    enabled: sim !== undefined,
    queryFn: () => apiGet("/api/recommendations", { query: { as_of: sim?.now_ts } }),
  });

  const error = simQuery.error ?? list.error;
  return (
    <div>
      <PageHeader title="Approvals" />
      {error !== null ? (
        <LoadError error={error} />
      ) : sim === undefined || list.data === undefined ? (
        <div aria-busy="true" aria-label="Loading approvals" className="space-y-4">
          <Skeleton className="h-11 rounded-chip" />
          <div className={COLUMNS}>
            <Skeleton className="h-64 rounded-panel" />
            <Skeleton className="h-96 rounded-panel" />
          </div>
        </div>
      ) : (
        <Approvals sim={sim} recs={list.data} />
      )}
    </div>
  );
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
  const next = tab === "waiting" ? shown.find((rec) => rec.id !== justDecided) : undefined;
  const clearToast = useCallback(() => setToast(null), []);
  const detailRef = useRef<HTMLDivElement>(null);

  function select(recId: number) {
    setParams({ id: String(recId) }, { replace: true, preventScrollReset: true });
    setJustDecided(null);
    decision.reset();
    // On a phone the detail is below the list, out of sight, so a press would seem to do nothing.
    const detail = detailRef.current;
    if (detail !== null && detail.getBoundingClientRect().top > window.innerHeight / 2) {
      detail.scrollIntoView({ block: "start" });
    }
  }

  function decide(recId: number, choice: DecisionInput["decision"], reason?: string) {
    decision.mutate(
      { recId, decision: choice, reason, name: ROLE_NAMES[role] },
      {
        onSuccess: () => {
          setRejecting(false);
          setParams({ id: String(recId) }, { replace: true, preventScrollReset: true });
          setJustDecided(recId);
          setToast(TOASTS[choice]);
        },
      },
    );
  }

  return (
    <div>
      <Tabs.Root
        value={tab}
        onValueChange={(value) => {
          const next = TABS.find((candidate) => candidate === value);
          if (next === undefined) return;
          setTab(next);
          setParams({}, { replace: true, preventScrollReset: true });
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
              className="-mb-px min-h-11 border-b-2 border-transparent px-2 py-2 text-sm font-medium whitespace-nowrap text-lichen sm:px-3 sm:text-base aria-selected:border-forest aria-selected:text-forest hover:text-forest"
            >
              {TAB_NAMES[name]} ({byTab(recs, name).length})
            </Tabs.Trigger>
          ))}
        </Tabs.List>
        {TABS.map((name) => (
          <Tabs.Content key={name} value={name} className="mt-5">
            {selected === undefined ? (
              <p className="max-w-[72ch] text-lichen">{EMPTY_TABS[name]}</p>
            ) : (
              <div className={COLUMNS}>
                {shown.length === 0 ? (
                  <p className="max-w-[72ch] text-lichen">{EMPTY_TABS[name]}</p>
                ) : (
                  <ul
                    aria-label={`${TAB_NAMES[name]} recommendations`}
                    className="divide-y divide-rule self-start overflow-hidden rounded-panel border border-rule bg-paper shadow-card"
                  >
                    {shown.map((rec) => (
                      <li key={rec.id}>
                        <RecommendationRow
                          rec={rec}
                          selected={rec.id === selected.id}
                          onSelect={() => select(rec.id)}
                        />
                      </li>
                    ))}
                  </ul>
                )}
                <SelectedDetail
                  ref={detailRef}
                  sim={sim}
                  recId={selected.id}
                  pending={decision.isPending}
                  error={decision.error === null ? null : messageOf(decision.error)}
                  justDecided={justDecided === selected.id}
                  onApprove={() => decide(selected.id, "approve")}
                  onLater={() => decide(selected.id, "later")}
                  onReject={() => setRejecting(true)}
                  onNext={next === undefined ? undefined : () => select(next.id)}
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
  ref: Ref<HTMLDivElement>;
  sim: SimStatusDto;
  recId: number;
  pending: boolean;
  error: string | null;
  justDecided: boolean;
  onApprove: () => void;
  onLater: () => void;
  onReject: () => void;
  onNext?: () => void;
};

function SelectedDetail({ ref, sim, recId, ...decisionProps }: SelectedDetailProps) {
  const { role } = useRole();
  const detail = useQuery({
    ...clockQuery(sim, "recommendation", recId),
    queryFn: () =>
      apiGet("/api/recommendations/{rec_id}", {
        path: { rec_id: recId },
        query: { as_of: sim.now_ts },
      }),
  });
  if (detail.error !== null) return <LoadError error={detail.error} />;
  if (detail.data === undefined) {
    return (
      // Its own key, so the loaded detail does not fade in from the placeholder's grey.
      <div
        key="loading"
        aria-busy="true"
        aria-label="Loading the recommendation"
        ref={ref}
        className="h-[32rem] scroll-mt-20 rounded-panel shimmer"
      />
    );
  }
  // Beside the list, the detail stays in view while the list scrolls. It ends above the demo dock
  // even before the page is scrolled, so the decision buttons at its foot are always in view and a
  // long detail scrolls on its own; it takes focus for that.
  return (
    <div
      key="detail"
      ref={ref}
      tabIndex={0}
      role="region"
      aria-label="Selected recommendation"
      className="scroll-mt-20 rounded-panel border border-rule bg-paper shadow-card lg:sticky lg:top-[72px] lg:max-h-[max(26rem,calc(100dvh-24rem))] lg:self-start lg:overflow-y-auto"
    >
      <RecommendationDetail detail={detail.data} role={role} mode={sim.mode} {...decisionProps} />
    </div>
  );
}

function messageOf(error: Error): string {
  return error instanceof ApiError ? error.message : SERVER_UNREACHABLE;
}
