import { useQuery } from "@tanstack/react-query";
import { ApiError, apiGet, SERVER_UNREACHABLE } from "../api/client";
import { clockQuery, usePlant, useSim } from "../api/queries";
import type { PlannedHeatDto } from "../api/types";
import { heatsOnDay, stripHeats, tariffSegments } from "../lib/dayStrip";
import { formatPlantDate, plantMidnight } from "../lib/format";
import { isWorkingDate } from "../lib/planDates";
import { DayStrip } from "./DayStrip";

const DAY_SECONDS = 86_400;
// A heat that starts before midnight taps well within this time after it.
const HEAT_SPILL_SECONDS = 4 * 3600;
// The plant follows a melting plan only once the supervisor has approved it.
const PLAN_IN_FORCE = new Set(["in_effect", "verified", "drifting"]);

/**
 * The day strip for the simulated day, or for an earlier `date` (YYYY-MM-DD): the heats so far
 * and the approved plan's heats to come.
 */
export function TodayStrip({ animate = false, date }: { animate?: boolean; date?: string }) {
  const sim = useSim().data;
  const plant = usePlant().data;
  const day = date ?? sim?.date;
  const dayStart = day === undefined ? 0 : plantMidnight(day);

  const heats = useQuery({
    ...clockQuery(sim, "heats", day),
    enabled: sim !== undefined,
    queryFn: () =>
      apiGet("/api/heats", {
        // Also the heat that started before midnight and tapped after it.
        query: {
          from: dayStart,
          to: dayStart + DAY_SECONDS + HEAT_SPILL_SECONDS,
          as_of: sim?.now_ts,
        },
      }),
  });
  // Melting plans start with the improvement phase, and the plant is closed on Sundays, so the
  // other days have none to ask for.
  const planExpected = sim?.phase === "improving" && day !== undefined && isWorkingDate(day);
  const plan = useQuery({
    ...clockQuery(sim, "plan-heats", day),
    enabled: planExpected,
    queryFn: () => approvedPlanHeats(day ?? "", sim?.now_ts ?? 0),
  });

  const error = heats.error ?? plan.error;
  if (error !== null) {
    return (
      <p role="alert" className="max-w-[72ch] text-brick">
        {error instanceof ApiError ? error.message : SERVER_UNREACHABLE}
      </p>
    );
  }
  if (
    sim === undefined ||
    plant === undefined ||
    heats.data === undefined ||
    (planExpected && plan.isPending)
  ) {
    return <div aria-label="Loading the day strip" className="h-36 shimmer" />;
  }
  return (
    <DayStrip
      heats={stripHeats(heatsOnDay(heats.data, dayStart), plan.data ?? null, sim.now_ts)}
      segments={tariffSegments(plant.tariff_segments)}
      dayStartTs={dayStart}
      nowTs={sim.now_ts}
      animate={animate}
      dayLabel={day === sim.date ? "Today" : formatPlantDate(dayStart)}
    />
  );
}

async function approvedPlanHeats(date: string, asOf: number): Promise<PlannedHeatDto[] | null> {
  try {
    const plan = await apiGet("/api/schedule/{plan_date}", {
      path: { plan_date: date },
      query: { as_of: asOf },
    });
    return plan.recommendation_status !== null && PLAN_IN_FORCE.has(plan.recommendation_status)
      ? plan.heats
      : null;
  } catch (error) {
    // No plan was made for this day (learning phase, Sundays): the strip shows the heats only.
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}
