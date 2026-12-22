import { useQuery } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { useCallback, useId, useState } from "react";
import { planFor } from "../api/schedule";
import { clockQuery, useDecision, usePlant, useSim } from "../api/queries";
import type { DemandResponseDto, SchedulePlanDto, SimStatusDto } from "../api/types";
import { ROLE_NAMES, SUPERVISOR_DECIDES, useRole } from "../app/role";
import { Button } from "../components/Button";
import { LimitMargins } from "../components/LimitMargins";
import { LiveModeOffer } from "../components/LiveModeOffer";
import { LoadError } from "../components/LoadError";
import { PageHeader } from "../components/PageHeader";
import { Panel } from "../components/Panel";
import { PlanStrips, PlanTable } from "../components/PlanComparison";
import { ProvenanceChip } from "../components/ProvenanceChip";
import { TariffHoursCompare } from "../components/TariffHoursCompare";
import { Toast } from "../components/Toast";
import { tariffSegments } from "../lib/dayStrip";
import {
  defaultPlanDate,
  isWorkingDate,
  nextWorkingDate,
  previousWorkingDate,
} from "../lib/planDates";
import { formatInr, formatPlantDate, plantMidnight } from "../lib/format";
import { STATUS_WORDS } from "../lib/recommendations";
import { PanelSkeleton } from "../components/Skeleton";

// The first day a melting plan can be for: day 32, planned on day 31 (the improvement phase).
const FIRST_PLAN_DATE = "2026-02-02";

export function MeltingPlanPage() {
  const simQuery = useSim();
  const plantQuery = usePlant();
  const sim = simQuery.data;
  const [chosen, setChosen] = useState<string | null>(null);
  const date = chosen ?? (sim === undefined ? null : defaultPlanDate(sim));
  const improving = sim?.phase === "improving";

  const plan = useQuery({
    ...clockQuery(sim, "schedule", date),
    enabled: improving && date !== null,
    queryFn: () => planFor(date ?? "", sim?.now_ts ?? 0),
  });

  const error = simQuery.error ?? plantQuery.error ?? plan.error;
  const day = date === null ? null : formatPlantDate(plantMidnight(date));
  return (
    <div>
      <PageHeader
        title={day === null ? "Melting plan" : `Melting plan for ${day}`}
        actions={
          sim !== undefined &&
          date !== null && (
            <DatePicker date={date} maxDate={nextWorkingDate(sim.date)} onChange={setChosen} />
          )
        }
      />
      {error !== null ? (
        <LoadError error={error} />
      ) : sim === undefined || plantQuery.data === undefined || date === null ? (
        <PanelSkeleton label="Loading" />
      ) : !improving ? (
        <p className="max-w-[72ch] text-lichen">
          Melting plans start in week 5, once UrjaNetra has learned the plant's normal pattern.
        </p>
      ) : plan.isPending ? (
        <PanelSkeleton label="Loading" />
      ) : plan.data === null || plan.data === undefined ? (
        <p className="max-w-[72ch] text-lichen">
          {isWorkingDate(date)
            ? `No melting plan has been made for ${day} yet. Plans for the next working day are made at 18:00.`
            : "Sunday is the weekly off, so there is no melting plan."}
        </p>
      ) : (
        <Plan
          plan={plan.data}
          sim={sim}
          segments={tariffSegments(plantQuery.data.tariff_segments)}
        />
      )}
    </div>
  );
}

type PlanProps = {
  plan: SchedulePlanDto;
  sim: SimStatusDto;
  segments: ReturnType<typeof tariffSegments>;
};

function Plan({ plan, sim, segments }: PlanProps) {
  const feasible = plan.status !== "infeasible";
  return (
    <div className="space-y-6">
      {plan.demand_response !== null && <DemandResponseNotice request={plan.demand_response} />}
      <PlanResult plan={plan} sim={sim} />
      <Panel title="The heats through the day">
        <PlanStrips plan={plan} segments={segments} nowTs={sim.now_ts} />
      </Panel>
      {feasible && (
        <Panel
          title="Limits"
          description="The limits this plan had to keep, and how close it comes to each."
        >
          <LimitMargins margins={plan.margins} heats={plan.heats.length} />
        </Panel>
      )}
      <TariffHoursCompare planDate={plan.plan_date} asOf={sim.now_ts} />
    </div>
  );
}

/** The answer first: what the plan saves, whether it is approved, and the button to approve it. */
function PlanResult({ plan, sim }: { plan: SchedulePlanDto; sim: SimStatusDto }) {
  const { role } = useRole();
  const decision = useDecision();
  const [toast, setToast] = useState<string | null>(null);
  const clearToast = useCallback(() => setToast(null), []);
  const date = formatPlantDate(plantMidnight(plan.plan_date));
  const weekday = date.split(" ")[0];
  const feasible = plan.status !== "infeasible";
  const status = plan.recommendation_status;
  const saving = plan.habit_cost_inr - plan.plan_cost_inr;

  if (!feasible) {
    return (
      <section
        aria-label="Result"
        className="max-w-[80ch] rounded-panel border border-rule bg-paper p-4 shadow-card md:p-6"
      >
        <p className="font-display text-[21px] leading-7 font-semibold">
          The usual pattern stays in force.
        </p>
        {plan.explanation !== null && <p className="mt-2">{plan.explanation}</p>}
      </section>
    );
  }
  return (
    <section
      aria-label="Result"
      className="grid grid-cols-1 gap-x-12 gap-y-6 rounded-panel border border-rule bg-paper p-4 shadow-card md:p-6 xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]"
    >
      <div>
        <div className="flex flex-wrap items-center gap-2">
          {status !== null && (
            <p className="rounded-chip border border-rule px-2 py-0.5 text-sm font-medium">
              {STATUS_WORDS[status]}
            </p>
          )}
          <ProvenanceChip kind="projected" />
        </div>
        <p className="mt-3 font-display text-[36px] leading-10 font-semibold tracking-[-0.01em]">
          <span className={saving > 0 ? "text-field" : ""}>{formatInr(Math.abs(saving))}</span>{" "}
          {saving >= 0 ? "less" : "more"}
        </p>
        <p className="mt-1 text-lichen">
          in energy cost than the usual pattern, for the same {plan.heats.length} heats.
        </p>
        {plan.explanation !== null && <p className="mt-3 max-w-[60ch]">{plan.explanation}</p>}
        {status === "proposed" && plan.recommendation_id !== null && (
          <div className="mt-5 space-y-3">
            {role !== "supervisor" ? (
              <p className="text-lichen">{SUPERVISOR_DECIDES}</p>
            ) : (
              <>
                <Button
                  variant="primary"
                  disabled={decision.isPending || sim.mode === "story"}
                  onClick={() => {
                    const recId = plan.recommendation_id;
                    if (recId === null) return;
                    decision.mutate(
                      { recId, decision: "approve", name: ROLE_NAMES[role] },
                      { onSuccess: () => setToast(`Plan approved for ${date}.`) },
                    );
                  }}
                >
                  Approve plan for {weekday}
                </Button>
                {sim.mode === "story" && <LiveModeOffer action="decide" />}
              </>
            )}
            {decision.error !== null && <LoadError error={decision.error} />}
          </div>
        )}
      </div>
      <PlanTable plan={plan} />
      <Toast message={toast} onDone={clearToast} />
    </section>
  );
}

/** A DISCOM's request to keep the load down for some hours, which the plan has to respect. */
function DemandResponseNotice({ request }: { request: DemandResponseDto }) {
  return (
    <p className="rounded-panel border border-molten bg-sun-band/25 p-4">
      The DISCOM asked the plant to keep its load under {request.limit_kw.toLocaleString("en-IN")}{" "}
      kW from {clock(request.start_minute)} to {clock(request.end_minute)}, because {request.reason}
      . This plan keeps melting out of those hours.
    </p>
  );
}

function clock(minute: number): string {
  const hours = String(Math.floor(minute / 60)).padStart(2, "0");
  return `${hours}:${String(minute % 60).padStart(2, "0")}`;
}

function DatePicker({
  date,
  maxDate,
  onChange,
}: {
  date: string;
  maxDate: string;
  onChange: (date: string) => void;
}) {
  const id = useId();
  const previous = previousWorkingDate(date);
  const next = nextWorkingDate(date);
  return (
    <>
      <div>
        <label htmlFor={id} className="block text-sm text-lichen">
          Plan for
        </label>
        <input
          id={id}
          type="date"
          value={date}
          min={FIRST_PLAN_DATE}
          max={maxDate}
          onChange={(event) => {
            const picked = event.target.value;
            if (picked >= FIRST_PLAN_DATE && picked <= maxDate) onChange(picked);
          }}
          className="min-h-11 rounded-control border border-rule bg-paper px-2 hover:border-lichen"
        />
      </div>
      <div className="flex gap-2">
        <Button
          aria-label="Previous working day"
          disabled={previous < FIRST_PLAN_DATE}
          onClick={() => onChange(previous)}
          className="px-2.5"
        >
          <ChevronLeft aria-hidden size={20} />
        </Button>
        <Button
          aria-label="Next working day"
          disabled={next > maxDate}
          onClick={() => onChange(next)}
          className="px-2.5"
        >
          <ChevronRight aria-hidden size={20} />
        </Button>
      </div>
    </>
  );
}
