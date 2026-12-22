import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { Link } from "react-router";
import { apiGet } from "../api/client";
import { clockQuery, useSim } from "../api/queries";
import type {
  MachineHealthDto,
  MachineSeriesDto,
  RecommendationDto,
  SimStatusDto,
} from "../api/types";
import { ChartPanel } from "../charts/ChartPanel";
import { vibrationTrendOptions } from "../charts/options/vibrationTrend";
import { Button } from "../components/Button";
import { LoadError } from "../components/LoadError";
import { MotorHealthRow } from "../components/MotorHealthRow";
import { formatPlantDate, plantMidnight } from "../lib/format";
import { PageHeader } from "../components/PageHeader";
import { PanelSkeleton, Skeleton } from "../components/Skeleton";
import { needsAttention, worstFirst } from "../lib/machines";
import { tabOf } from "../lib/recommendations";

const DAY_SECONDS = 86_400;
const TREND_DAYS = 14;
// "Repair a motor or pump" in the action catalogue.
const REPAIR = "A10";
// The story's first day (domain/time.py SIM_DAY_1).
const FIRST_DATE = "2026-01-05";

/** Each motor's health, its days to the alarm level and 14 days of vibration (DESIGN.md 8.6). */
export function MachinesPage() {
  const simQuery = useSim();
  const sim = simQuery.data;
  const machines = useQuery({
    ...clockQuery(sim, "machines"),
    enabled: sim !== undefined,
    queryFn: () => apiGet("/api/machines", { query: { as_of: sim?.now_ts } }),
  });

  // The same request as the Approvals screen, for the repair recommended for a motor.
  const recommendations = useQuery({
    ...clockQuery(sim, "recommendations", "all"),
    enabled: sim !== undefined,
    queryFn: () => apiGet("/api/recommendations", { query: { as_of: sim?.now_ts } }),
  });

  const error = simQuery.error ?? machines.error ?? recommendations.error;
  return (
    <div>
      <PageHeader
        title="Machine health"
        description="Each motor's health score compares its vibration and temperature with its own normal behaviour from the first four weeks. A warning gives maintenance time to plan a repair."
      />
      {error !== null ? (
        <LoadError error={error} />
      ) : sim === undefined || machines.data === undefined ? (
        <PanelSkeleton label="Loading" bodyClassName="h-12" />
      ) : (
        <div className="space-y-6">
          {worstFirst(machines.data).map((machine) => (
            <Motor
              key={machine.motor_id}
              machine={machine}
              sim={sim}
              repair={repairFor(machine, recommendations.data ?? [])}
            />
          ))}
        </div>
      )}
    </div>
  );
}

/** The newest repair recommended for this motor. */
function repairFor(machine: MachineHealthDto, recommendations: RecommendationDto[]) {
  return recommendations
    .filter((rec) => rec.action_code === REPAIR && rec.target === machine.motor_id)
    .sort((a, b) => b.id - a.id)
    .at(0);
}

function Motor({
  machine,
  sim,
  repair,
}: {
  machine: MachineHealthDto;
  sim: SimStatusDto;
  repair: RecommendationDto | undefined;
}) {
  // A motor with a problem shows its vibration at once; for the others it is one press away.
  const state = machine.latest?.state;
  const attention = needsAttention(state);
  const [chosen, setChosen] = useState<boolean | null>(null);
  const open = chosen ?? (attention || state === "watch");
  return (
    <MotorHealthRow
      machine={machine}
      day={sim.day}
      chart={open ? <VibrationChart sim={sim} machine={machine} /> : null}
      actions={
        <>
          {attention && repair !== undefined && (
            <Link
              to={`/approvals?id=${repair.id}`}
              className="inline-flex min-h-11 items-center rounded-control border border-field bg-field px-4 font-medium text-paper hover:border-forest hover:bg-forest"
            >
              {tabOf(repair.status) === "waiting"
                ? "Review the recommended repair"
                : "See the repair decision"}
            </Link>
          )}
          <Button aria-expanded={open} onClick={() => setChosen(!open)}>
            {open ? "Hide vibration" : "Show vibration"}
          </Button>
        </>
      }
    />
  );
}

function VibrationChart({ sim, machine }: { sim: SimStatusDto; machine: MachineHealthDto }) {
  const firstTs = plantMidnight(FIRST_DATE);
  const fromTs = Math.max(firstTs, sim.now_ts - TREND_DAYS * DAY_SECONDS);
  // The API needs a range that ends after it starts, even at the story's first minute.
  const toTs = Math.max(sim.now_ts, fromTs + 60);
  const series = useQuery({
    ...clockQuery(sim, "machine-series", machine.motor_id),
    queryFn: () =>
      apiGet("/api/machines/{motor_id}/series", {
        path: { motor_id: machine.motor_id },
        query: { from: fromTs, to: toTs, as_of: sim.now_ts },
      }),
  });

  if (series.error !== null) return <LoadError error={series.error} />;
  if (series.data === undefined) return <Skeleton className="h-96 rounded-control" />;
  return <Trend series={series.data} machine={machine} />;
}

function Trend({ series, machine }: { series: MachineSeriesDto; machine: MachineHealthDto }) {
  const options = useMemo(
    () => vibrationTrendOptions(series, machine.warn_mm_s, machine.alarm_mm_s),
    [series, machine],
  );
  const medians = machine.history.filter((day) => day.vib_median_mm_s !== null);
  const first = medians.at(0)?.vib_median_mm_s;
  const last = medians.at(-1)?.vib_median_mm_s;
  const summary =
    first === undefined || first === null || last === undefined || last === null
      ? "Vibration readings every 10 minutes."
      : first.toFixed(1) === last.toFixed(1)
        ? `The daily median vibration stayed at about ${last.toFixed(1)} mm/s over these days.`
        : `The daily median vibration ${last > first ? "rose" : "fell"} from ${first.toFixed(1)} ` +
          `to ${last.toFixed(1)} mm/s over these days.`;

  return (
    <ChartPanel
      nested
      title="Vibration over the last 14 days, mm/s"
      summary={summary}
      options={options}
      table={
        <table className="w-full text-sm">
          <caption className="sr-only">Daily median vibration and health</caption>
          <thead className="text-left text-lichen">
            <tr className="border-b border-rule">
              <th className="py-2 font-medium">Day</th>
              <th className="py-2 text-right font-medium">Median vibration</th>
              <th className="py-2 text-right font-medium">Health score</th>
              <th className="py-2 pl-4 font-medium">State</th>
            </tr>
          </thead>
          <tbody>
            {machine.history.map((day) => (
              <tr key={day.date} className="border-b border-rule">
                <td className="py-1">{formatPlantDate(plantMidnight(day.date))}</td>
                <td className="py-1 text-right">
                  {day.vib_median_mm_s === null ? "" : `${day.vib_median_mm_s.toFixed(1)} mm/s`}
                </td>
                <td className="py-1 text-right">
                  {day.score === null ? "" : Math.round(day.score)}
                </td>
                <td className="py-1 pl-4">
                  {day.state.charAt(0).toUpperCase() + day.state.slice(1)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      }
    />
  );
}
