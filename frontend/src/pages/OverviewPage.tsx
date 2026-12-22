import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link } from "react-router";
import { ApiError, apiGet, SERVER_UNREACHABLE } from "../api/client";
import { clockQuery, useSim } from "../api/queries";
import type { MvDayDto, MvSummaryDto, RecommendationDto } from "../api/types";
import { SUPERVISOR_DECIDES, useRole, type Role } from "../app/role";
import { CalendarClock, ClipboardCheck, Cog, Gauge, PiggyBank } from "lucide-react";
import { BentoCard } from "../components/BentoCard";
import { CountUp } from "../components/CountUp";
import { LoadError } from "../components/LoadError";
import { ProvenanceChip } from "../components/ProvenanceChip";
import { SecRuler } from "../components/SecRuler";
import { Sparkline } from "../components/Sparkline";
import { SummarySentence } from "../components/SummarySentence";
import { TodayStrip } from "../components/TodayStrip";
import { formatInr, formatKwh, formatSec } from "../lib/format";
import { machineHealthSummary } from "../lib/machines";
import { savingTrend, savingTrendSentence } from "../lib/savingTrend";
import { summarySentence, weekSummary, type GuardrailSummary } from "../lib/summary";
import { Skeleton } from "../components/Skeleton";
import { Term } from "../components/Term";

// The deck's projected plant SEC after the low-cost measures (928 to 830 kWh/t).
const PLANT_SEC_TARGET = 830;
const SHOWN_DECISIONS = 3;
const STATE_WORDS: Record<GuardrailSummary["state"], string> = {
  checking: "Checking",
  holds: "Holds",
  drifts: "Drifts",
};
const STRIP_FILLED_KEY = "urjanetra.dayStripFilled";

// The day strip fills from midnight to now the first time Overview loads in a browser session
// (DESIGN.md section 13). Read once per page load, so a remount does not play it again.
let stripFillPending = takeFirstVisit();

function takeFirstVisit(): boolean {
  try {
    if (sessionStorage.getItem(STRIP_FILLED_KEY) !== null) return false;
    sessionStorage.setItem(STRIP_FILLED_KEY, "1");
    return true;
  } catch {
    // Storage can be blocked (private windows); the strip then simply does not animate.
    return false;
  }
}

export function OverviewPage() {
  const { role } = useRole();
  const simQuery = useSim();
  const sim = simQuery.data;
  const asOf = sim?.now_ts;
  const [animateStrip] = useState(() => stripFillPending);
  useEffect(() => {
    stripFillPending = false;
  }, []);

  const kpis = useQuery({
    ...clockQuery(sim, "kpis", "week"),
    enabled: sim !== undefined,
    queryFn: () => apiGet("/api/kpis/summary", { query: { period: "week", as_of: asOf } }),
  });
  const mvDays = useQuery({
    ...clockQuery(sim, "mv-days"),
    enabled: sim !== undefined,
    queryFn: () => apiGet("/api/mv/days", { query: { as_of: asOf } }),
  });
  const mvSummary = useQuery({
    ...clockQuery(sim, "mv-summary"),
    enabled: sim !== undefined,
    queryFn: () => apiGet("/api/mv/summary", { query: { as_of: asOf } }),
  });
  const waiting = useQuery({
    ...clockQuery(sim, "recommendations", "proposed"),
    enabled: sim !== undefined,
    queryFn: () => apiGet("/api/recommendations", { query: { status: "proposed", as_of: asOf } }),
  });

  const error = [simQuery, kpis, mvDays, mvSummary, waiting].find(
    (query) => query.error !== null,
  )?.error;
  if (error !== undefined && error !== null) {
    return <LoadError error={error} />;
  }
  if (
    sim === undefined ||
    kpis.data === undefined ||
    mvDays.data === undefined ||
    mvSummary.data === undefined ||
    waiting.data === undefined
  ) {
    return <LoadingOverview />;
  }

  const summary = weekSummary(sim, kpis.data, mvDays.data);
  const values = [summary.sec, summary.baselineSec, PLANT_SEC_TARGET].filter(
    (value): value is number => value !== null,
  );
  // A bento grid (DESIGN.md section 8.1): tiles that open a screen are whole-tile links; the
  // day strip and the decisions keep their own controls, so they are plain tiles.
  return (
    <div className="space-y-6">
      <h1 className="sr-only">Overview</h1>
      <SummarySentence text={summarySentence(summary)} />
      {/* The tiles below are links and cannot hold the explanations, so they sit here. */}
      <p role="group" aria-label="What these words mean" className="-mt-2 text-sm text-lichen">
        What these words mean: <Term name="sec">kWh per tonne</Term>,{" "}
        <Term name="adjustedBaseline">adjusted baseline</Term> and{" "}
        <Term name="guardrails">guardrails</Term>.
      </p>
      <div className="grid grid-cols-1 gap-4 md:gap-6 lg:grid-cols-3">
        <SavingPanel summary={mvSummary.data} days={mvDays.data} guardrail={summary.guardrail} />
        <BentoCard
          title="Energy per tonne this week"
          icon={Gauge}
          to="/energy"
          opens="Energy"
          className="lg:col-span-2"
        >
          {summary.sec === null ? (
            <p className="max-w-[72ch] text-lichen">No heats have been tapped this week yet.</p>
          ) : (
            <>
              <SecHeadline sec={summary.sec} baseline={summary.baselineSec} />
              <SecRuler
                label="Energy per tonne (plant), kWh per tonne of liquid metal"
                min={Math.min(600, Math.floor((Math.min(...values) - 50) / 100) * 100)}
                max={Math.max(1000, Math.ceil((Math.max(...values) + 50) / 100) * 100)}
                baseline={summary.baselineSec}
                target={PLANT_SEC_TARGET}
                current={summary.sec}
              />
            </>
          )}
        </BentoCard>
        <BentoCard
          title="Today: tariff hours and furnace heats"
          icon={CalendarClock}
          className="lg:col-span-3"
        >
          <TodayStrip animate={animateStrip} />
        </BentoCard>
        <DecisionsPanel role={role} waiting={waiting.data} />
        <MachinesPanel />
      </div>
    </div>
  );
}

/** The week's figure and how far it is from the baseline, above the scale that shows both. */
function SecHeadline({ sec, baseline }: { sec: number; baseline: number | null }) {
  const change = baseline === null ? null : Math.round(((sec - baseline) / baseline) * 100);
  return (
    <div className="mb-5 flex flex-wrap items-baseline gap-x-4 gap-y-1">
      <p className="font-display text-[36px] leading-10 font-semibold">
        <CountUp value={sec} format={formatSec} />
      </p>
      {change !== null && (
        <p className={change < 0 ? "font-medium text-field" : "text-lichen"}>
          {change === 0
            ? "Level with the adjusted baseline"
            : `${Math.abs(change)}% ${change < 0 ? "below" : "above"} the adjusted baseline`}
        </p>
      )}
    </div>
  );
}

/** The motors at a glance; it loads on its own, so a slow answer does not hold up the page. */
function MachinesPanel() {
  const simQuery = useSim();
  const sim = simQuery.data;
  const machines = useQuery({
    ...clockQuery(sim, "machines"),
    enabled: sim !== undefined,
    queryFn: () => apiGet("/api/machines", { query: { as_of: sim?.now_ts } }),
  });
  const health = machines.data === undefined ? null : machineHealthSummary(machines.data);
  return (
    <BentoCard title="Machine health" icon={Cog} to="/machines" opens="Machines">
      {machines.error !== null ? (
        <p className="text-brick">
          {machines.error instanceof ApiError ? machines.error.message : SERVER_UNREACHABLE}
        </p>
      ) : health === null ? (
        <Skeleton className="h-12 rounded-control" />
      ) : (
        <p className={health.attention > 0 ? "font-medium text-brick" : ""}>{health.text}</p>
      )}
    </BentoCard>
  );
}

function DecisionsPanel({ role, waiting }: { role: Role; waiting: RecommendationDto[] }) {
  const supervisor = role === "supervisor";
  const title = supervisor ? "Waiting for your decision" : "Waiting for a decision";
  const shown = [...waiting]
    .sort((a, b) => b.expected_inr_per_day - a.expected_inr_per_day)
    .slice(0, SHOWN_DECISIONS);

  return (
    <BentoCard title={title} icon={ClipboardCheck} className="lg:col-span-2">
      {waiting.length === 0 ? (
        <p className="max-w-[72ch] text-lichen">
          No decisions are waiting. New recommendations appear after each shift.
        </p>
      ) : (
        <ul aria-label={title} className="border-b border-rule">
          {shown.map((rec) => (
            <li
              key={rec.id}
              className="flex items-start justify-between gap-4 border-t border-rule py-3"
            >
              <div className="min-w-0">
                <h3 className="font-semibold">{rec.title}</h3>
                <p className="text-sm text-lichen">{benefit(rec)}</p>
              </div>
              {supervisor && (
                <Link
                  to={`/approvals?id=${rec.id}`}
                  className="min-h-11 shrink-0 rounded-control border border-rule bg-paper px-4 py-2 font-medium text-forest not-disabled:hover:border-lichen not-disabled:hover:bg-mist"
                >
                  Review
                </Link>
              )}
            </li>
          ))}
        </ul>
      )}
      {waiting.length > SHOWN_DECISIONS && (
        <Link
          to="/approvals"
          className="mt-3 inline-block font-medium underline underline-offset-2 hover:decoration-2"
        >
          See all {waiting.length} waiting decisions
        </Link>
      )}
      {!supervisor && waiting.length > 0 && (
        <p className="mt-3 text-sm text-lichen">{SUPERVISOR_DECIDES}</p>
      )}
    </BentoCard>
  );
}

function SavingPanel({
  summary,
  days,
  guardrail,
}: {
  summary: MvSummaryDto;
  days: MvDayDto[];
  guardrail: GuardrailSummary | null;
}) {
  const saving = summary.energy_saving_inr + summary.tod_saving_inr;
  const trend = savingTrend(days);
  return (
    <BentoCard title="Verified saving so far" icon={PiggyBank} to="/savings" opens="Savings">
      {summary.counted_days === 0 ? (
        <p className="max-w-[72ch] text-lichen">
          Savings are verified from week 5, once the baseline has been learned.
        </p>
      ) : (
        <>
          {/* The tile is a third of the row on wide screens, so the figure's size follows the
              tile's width, not the window's; a lakh or crore figure then never runs past it. */}
          <div className="@container">
            <p className="font-display text-[36px] leading-10 font-semibold @xs:text-[48px] @xs:leading-[52px]">
              <CountUp value={saving} format={formatInr} />
            </p>
          </div>
          <div className="mt-2">
            <ProvenanceChip kind="verified" />
          </div>
          <p className="mt-3 text-sm text-lichen">
            {summary.counted_days} days counted, {formatKwh(summary.avoided_kwh)} avoided.
          </p>
          {trend.dayCount > 0 && (
            <div className="mt-4 flex items-center gap-3 border-t border-rule pt-4">
              <Sparkline points={trend.points} />
              <p className="text-sm">{savingTrendSentence(trend)}</p>
            </div>
          )}
        </>
      )}
      {guardrail !== null && (
        <p className="mt-2 text-sm font-medium">{`Guardrails: ${STATE_WORDS[guardrail.state]}`}</p>
      )}
    </BentoCard>
  );
}

function benefit(rec: RecommendationDto): string {
  if (rec.expected_inr_per_day > 0) {
    return `Expected saving about ${formatInr(rec.expected_inr_per_day)} per day.`;
  }
  return rec.source_type === "health"
    ? "Avoids a likely breakdown."
    : "No energy saving is expected from this change.";
}

function LoadingOverview() {
  return (
    <div aria-busy="true" aria-label="Loading the overview" className="space-y-10">
      <div className="space-y-3">
        <Skeleton className="h-9 w-4/5 max-w-2xl rounded-chip" />
        <Skeleton className="h-9 w-3/5 max-w-xl rounded-chip" />
      </div>
      <Skeleton className="h-24 rounded-chip" />
      <Skeleton className="h-40" />
      <div className="grid gap-8 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <Skeleton className="h-48 rounded-chip" />
        <Skeleton className="h-48 rounded-panel" />
      </div>
    </div>
  );
}
