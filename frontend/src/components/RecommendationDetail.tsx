import { usePlant } from "../api/queries";
import type { AuditEventDto, RecommendationDetailDto, SimStatusDto } from "../api/types";
import { SUPERVISOR_DECIDES, type Role } from "../app/role";
import { formatPlantTime } from "../lib/format";
import { usePrefersReducedMotion } from "../lib/motion";
import {
  evidenceItems,
  expectedEffect,
  isRecStatus,
  settingItems,
  STATUS_WORDS,
  targetName,
  whoDecides,
} from "../lib/recommendations";
import { ConstraintChecklist } from "./ConstraintChecklist";
import { EventHistory } from "./EventHistory";
import { LiveModeOffer } from "./LiveModeOffer";
import { Term } from "./Term";

type RecommendationDetailProps = {
  detail: RecommendationDetailDto;
  role: Role;
  mode: SimStatusDto["mode"];
  pending: boolean;
  error: string | null;
  /** The supervisor has just decided this one, so its new status gets the press effect. */
  justDecided: boolean;
  onApprove: () => void;
  onLater: () => void;
  onReject: () => void;
};

/** One recommendation: evidence, expected effect, limits checked, who decides and history. */
export function RecommendationDetail({
  detail,
  role,
  mode,
  pending,
  error,
  justDecided,
  onApprove,
  onLater,
  onReject,
}: RecommendationDetailProps) {
  const reduceMotion = usePrefersReducedMotion();
  const plant = usePlant().data;
  const evidence = evidenceItems(detail.evidence);
  const settings = settingItems(detail.params);

  return (
    <article aria-labelledby="detail-title" className="space-y-6">
      <header>
        <h2 id="detail-title" className="font-display text-[21px] leading-7 font-semibold">
          {detail.title}
        </h2>
        {detail.target !== null && (
          <p className="text-lichen">{targetName(detail.target, plant)}</p>
        )}
        <p
          className={`mt-2 inline-block rounded-chip border px-2 py-0.5 text-sm font-medium ${
            justDecided ? "border-field text-field" : "border-rule text-forest"
          } ${justDecided && !reduceMotion ? "stamp-press" : ""}`}
        >
          {statusLine(detail)}
        </p>
      </header>

      <section>
        <h3 className="font-medium">What we saw</h3>
        {evidence.length === 0 ? (
          <p className="text-lichen">No measurements were attached to this recommendation.</p>
        ) : (
          <dl className="mt-2 grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 gap-y-1 text-sm">
            {evidence.map((item) => (
              <div key={item.key} className="contents">
                <dt className="text-lichen">{item.label}</dt>
                <dd className="text-right">{item.value}</dd>
              </div>
            ))}
          </dl>
        )}
      </section>

      {settings.length > 0 && (
        <section>
          <h3 className="font-medium">What changes</h3>
          <ul className="mt-1 text-sm">
            {settings.map((item) => (
              <li key={item.key}>
                {item.label}: {item.value}
              </li>
            ))}
          </ul>
        </section>
      )}

      <section>
        <p>{expectedEffect(detail)}</p>
      </section>

      {detail.status === "proposed" && detail.approval_level !== "inform" && (
        <ApprovalSteps detail={detail} role={role} />
      )}

      <section>
        <h3 className="mb-2 font-medium">Limits checked</h3>
        <ConstraintChecklist report={detail.constraint_report} />
      </section>

      <section className="space-y-3">
        <p>{whoDecides(detail.approval_level)}</p>
        <DecisionArea
          detail={detail}
          role={role}
          mode={mode}
          pending={pending}
          onApprove={onApprove}
          onLater={onLater}
          onReject={onReject}
        />
        {error !== null && (
          <p role="alert" className="max-w-[72ch] text-brick">
            {error}
          </p>
        )}
      </section>

      <section>
        <h3 className="mb-2 font-medium">History</h3>
        <EventHistory events={detail.history} />
      </section>
    </article>
  );
}

// The daily melting plan: it takes effect on approval, and the guardrails do not check it.
const MELTING_PLAN = "A6";

/** What an approval sets off, in order, so the supervisor knows what follows a click. */
function ApprovalSteps({ detail, role }: { detail: RecommendationDetailDto; role: Role }) {
  const guardrails = <Term name="guardrails">guardrails</Term>;
  const steps =
    detail.action_code === MELTING_PLAN
      ? [
          <>The plan takes effect at once, and the furnaces follow it.</>,
          <>Melting plans are routine, so the {guardrails} do not check them.</>,
        ]
      : [
          <>The operator gets the instruction on WhatsApp, in Hindi.</>,
          <>The change takes effect when the operator replies 1 Done.</>,
          <>For the next 3 working days, the {guardrails} check output and rejects.</>,
          // A change with no energy saving says so above; the step would only repeat it.
          ...(detail.expected_kwh_per_day > 0
            ? [<>After that, the saving counts in Savings on each day the {guardrails} hold.</>]
            : []),
        ];
  return (
    <section>
      <h3 id="approval-steps" className="font-medium">
        {role === "supervisor" ? "If you approve" : "If the supervisor approves"}
      </h3>
      <ol aria-labelledby="approval-steps" className="mt-1 list-decimal space-y-1 pl-5 text-sm">
        {steps.map((step, index) => (
          <li key={index}>{step}</li>
        ))}
      </ol>
    </section>
  );
}

function DecisionArea({
  detail,
  role,
  mode,
  pending,
  onApprove,
  onLater,
  onReject,
}: Pick<
  RecommendationDetailProps,
  "detail" | "role" | "mode" | "pending" | "onApprove" | "onLater" | "onReject"
>) {
  if (role !== "supervisor") {
    return <p className="text-lichen">{SUPERVISOR_DECIDES}</p>;
  }
  if (detail.status === "blocked") {
    return (
      <p className="text-brick">
        Blocked by a limit. It cannot be approved while the limit above is not met.
      </p>
    );
  }
  if (detail.status !== "proposed") return null;

  // Story mode replays the story's own decisions; deciding changes the plant, so it needs Live.
  const story = mode === "story";
  return (
    <div className="space-y-2">
      {story && <LiveModeOffer action="decide" />}
      <div className="flex flex-wrap gap-3">
        <button
          type="button"
          onClick={onApprove}
          disabled={pending || story}
          className="min-h-11 rounded-control border border-field bg-field px-4 py-2 font-medium text-paper disabled:cursor-not-allowed disabled:opacity-50 not-disabled:hover:border-forest not-disabled:hover:bg-forest"
        >
          Approve
        </button>
        <button
          type="button"
          onClick={onLater}
          disabled={pending || story}
          className="min-h-11 rounded-control border border-rule bg-paper px-4 py-2 font-medium text-forest disabled:cursor-not-allowed disabled:opacity-50 not-disabled:hover:border-lichen not-disabled:hover:bg-mist"
        >
          Decide later
        </button>
        <button
          type="button"
          onClick={onReject}
          disabled={pending || story}
          className="min-h-11 rounded-control border border-brick bg-paper px-4 py-2 font-medium text-brick disabled:cursor-not-allowed disabled:opacity-50 not-disabled:hover:bg-brick/5"
        >
          Reject
        </button>
      </div>
    </div>
  );
}

/** "Approved by the Supervisor at 14:36", or just the status word while nobody has decided. */
function statusLine(detail: RecommendationDetailDto): string {
  const word = STATUS_WORDS[detail.status];
  const decision = [...detail.history].reverse().find(isStatusChange);
  if (decision === undefined || decision.actor_role === "system") return word;
  const actor = decision.actor_role.charAt(0).toUpperCase() + decision.actor_role.slice(1);
  return `${word} by the ${actor} at ${formatPlantTime(decision.ts_sim)}`;
}

function isStatusChange(event: AuditEventDto): boolean {
  const status = event.payload.status;
  return event.event_type === "status_changed" && typeof status === "string" && isRecStatus(status);
}
