import { useQuery } from "@tanstack/react-query";
import { useCallback, useId, useState } from "react";
import { ApiError, apiGet, SERVER_UNREACHABLE } from "../api/client";
import { clockQuery, useDecision, usePlant, useSim } from "../api/queries";
import type { DemandResponseDto, SchedulePlanDto, SimStatusDto } from "../api/types";
import { ROLE_NAMES, SUPERVISOR_DECIDES, useRole } from "../app/role";
import { LimitMargins } from "../components/LimitMargins";
import { PlanComparison } from "../components/PlanComparison";
import { TariffHoursCompare } from "../components/TariffHoursCompare";
import { Toast } from "../components/Toast";
import { tariffSegments } from "../lib/dayStrip";
import { formatPlantDate, plantMidnight } from "../lib/format";
import { STATUS_WORDS } from "../lib/recommendations";
import { PanelSkeleton } from "../components/Skeleton";

const DAY_SECONDS = 86_400;
// Plans for the next working day are made at 18:00 (runtime/pipeline.py PLANNING_HOUR).
const PLANNING_SECONDS = 18 * 3600;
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
  if (error !== null) return <LoadError error={error} />;
  if (sim === undefined || plantQuery.data === undefined || date === null) return <Loading />;

  const day = formatPlantDate(plantMidnight(date));
  return (
    <div className="space-y-8">
      <h1 className="font-display text-[24px] leading-8 font-semibold md:text-[36px] md:leading-[44px]">
        Melting plan for {day}
      </h1>
      <DatePicker date={date} maxDate={nextWorkingDate(sim.date)} onChange={setChosen} />
      {!improving ? (
        <p className="max-w-[72ch] text-lichen">
          Melting plans start in week 5, once UrjaNetra has learned the plant's normal pattern.
        </p>
      ) : plan.isPending ? (
        <Loading />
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

function Plan({
  plan,
  sim,
  segments,
}: {
  plan: SchedulePlanDto;
  sim: SimStatusDto;
  segments: ReturnType<typeof tariffSegments>;
}) {
  const { role } = useRole();
  const decision = useDecision();
  const [toast, setToast] = useState<string | null>(null);
  const clearToast = useCallback(() => setToast(null), []);
  const date = formatPlantDate(plantMidnight(plan.plan_date));
  const weekday = date.split(" ")[0];
  const feasible = plan.status !== "infeasible";
  const status = plan.recommendation_status;

  return (
    <div className="space-y-8">
      {plan.demand_response !== null && <DemandResponseNotice request={plan.demand_response} />}
      {plan.explanation !== null && <p className="max-w-[72ch]">{plan.explanation}</p>}
      {!feasible && <p className="max-w-[72ch] font-medium">The usual pattern stays in force.</p>}
      <PlanComparison plan={plan} segments={segments} nowTs={sim.now_ts} />
      {feasible && (
        <section>
          <h2 className="mb-2 font-display text-[21px] leading-7 font-semibold">Limits</h2>
          <LimitMargins margins={plan.margins} heats={plan.heats.length} />
        </section>
      )}
      <TariffHoursCompare planDate={plan.plan_date} asOf={sim.now_ts} />
      {feasible && (
        <section className="space-y-3">
          {status !== null && (
            <p className="inline-block rounded-chip border border-rule px-2 py-0.5 text-sm font-medium">
              {STATUS_WORDS[status]}
            </p>
          )}
          {role !== "supervisor" ? (
            <p className="text-lichen">{SUPERVISOR_DECIDES}</p>
          ) : status === "proposed" && plan.recommendation_id !== null ? (
            <div className="space-y-2">
              {sim.mode === "story" && (
                <p className="text-sm text-lichen">
                  The story shows its own decisions. Switch to Live mode to decide.
                </p>
              )}
              <button
                type="button"
                disabled={decision.isPending || sim.mode === "story"}
                onClick={() => {
                  const recId = plan.recommendation_id;
                  if (recId === null) return;
                  decision.mutate(
                    { recId, decision: "approve", name: ROLE_NAMES[role] },
                    { onSuccess: () => setToast(`Plan approved for ${date}.`) },
                  );
                }}
                className="min-h-11 rounded-control border border-field bg-field px-4 py-2 font-medium text-paper disabled:cursor-not-allowed disabled:opacity-50 not-disabled:hover:border-forest not-disabled:hover:bg-forest"
              >
                Approve plan for {weekday}
              </button>
              {decision.error !== null && (
                <p role="alert" className="max-w-[72ch] text-brick">
                  {decision.error instanceof ApiError ? decision.error.message : SERVER_UNREACHABLE}
                </p>
              )}
            </div>
          ) : null}
        </section>
      )}
      <Toast message={toast} onDone={clearToast} />
    </div>
  );
}

/** A DISCOM's request to keep the load down for some hours, which the plan has to respect. */
function DemandResponseNotice({ request }: { request: DemandResponseDto }) {
  return (
    <p className="max-w-[72ch] rounded-panel border border-molten bg-paper p-4">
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
  return (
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
  );
}

/** Tomorrow's plan once it has been made (18:00), otherwise the plan for today. */
function defaultPlanDate(sim: SimStatusDto): string {
  const planned = sim.now_ts - plantMidnight(sim.date) >= PLANNING_SECONDS;
  return planned || !isWorkingDate(sim.date) ? nextWorkingDate(sim.date) : sim.date;
}

async function planFor(date: string, asOf: number): Promise<SchedulePlanDto | null> {
  try {
    return await apiGet("/api/schedule/{plan_date}", {
      path: { plan_date: date },
      query: { as_of: asOf },
    });
  } catch (error) {
    // No plan was made for that day yet; the page says so.
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}

/** Sunday is the plant's weekly off. */
function isWorkingDate(isoDate: string): boolean {
  return new Date(`${isoDate}T00:00:00Z`).getUTCDay() !== 0;
}

function nextWorkingDate(isoDate: string): string {
  let next = new Date(`${isoDate}T00:00:00Z`).getTime() + DAY_SECONDS * 1000;
  while (!isWorkingDate(new Date(next).toISOString().slice(0, 10))) next += DAY_SECONDS * 1000;
  return new Date(next).toISOString().slice(0, 10);
}

function Loading() {
  return <PanelSkeleton label="Loading" />;
}

function LoadError({ error }: { error: Error }) {
  return (
    <p
      role="alert"
      className="max-w-[72ch] rounded-panel border border-brick bg-paper p-4 text-brick"
    >
      {error instanceof ApiError ? error.message : SERVER_UNREACHABLE}
    </p>
  );
}
