import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";
import { ApiError, apiGet, SERVER_UNREACHABLE } from "../api/client";
import { simQueryKey, useSim } from "../api/queries";
import type { MachineHealthDto, MachineSeriesDto, SimStatusDto } from "../api/types";
import { ChartPanel } from "../charts/ChartPanel";
import { useChartColors } from "../charts/useChart";
import { vibrationTrendOptions } from "../charts/options/vibrationTrend";
import { MotorHealthRow } from "../components/MotorHealthRow";
import { formatPlantDate, plantMidnight } from "../lib/format";

const DAY_SECONDS = 86_400;
const TREND_DAYS = 14;
// The story's first day (domain/time.py SIM_DAY_1).
const FIRST_DATE = "2026-01-05";

/** Each motor's health, its days to the alarm level and 14 days of vibration (DESIGN.md 8.6). */
export function MachinesPage() {
  const simQuery = useSim();
  const sim = simQuery.data;
  const machines = useQuery({
    queryKey: simQueryKey(sim, "machines"),
    enabled: sim !== undefined,
    queryFn: () => apiGet("/api/machines", { query: { as_of: sim?.now_ts } }),
  });

  const error = simQuery.error ?? machines.error;
  if (error !== null) return <LoadError error={error} />;
  if (sim === undefined || machines.data === undefined) return <Loading />;

  return (
    <div className="space-y-6">
      <h1 className="font-display text-heading font-semibold md:text-display">Machine health</h1>
      <p className="max-w-measure text-lichen">
        Each motor's health score compares its vibration and temperature with its own normal
        behaviour from the first four weeks. A warning gives maintenance time to plan a repair.
      </p>
      {machines.data.map((machine) => (
        <MotorHealthRow
          key={machine.motor_id}
          machine={machine}
          day={sim.day}
          chart={<VibrationChart sim={sim} machine={machine} />}
        />
      ))}
    </div>
  );
}

function VibrationChart({ sim, machine }: { sim: SimStatusDto; machine: MachineHealthDto }) {
  const firstTs = plantMidnight(FIRST_DATE);
  const fromTs = Math.max(firstTs, sim.now_ts - TREND_DAYS * DAY_SECONDS);
  // The API needs a range that ends after it starts, even at the story's first minute.
  const toTs = Math.max(sim.now_ts, fromTs + 60);
  const series = useQuery({
    queryKey: simQueryKey(sim, "machine-series", machine.motor_id),
    queryFn: () =>
      apiGet("/api/machines/{motor_id}/series", {
        path: { motor_id: machine.motor_id },
        query: { from: fromTs, to: toTs, as_of: sim.now_ts },
      }),
  });

  if (series.error !== null) return <LoadError error={series.error} />;
  if (series.data === undefined) return <Loading />;
  return <Trend series={series.data} machine={machine} />;
}

function Trend({ series, machine }: { series: MachineSeriesDto; machine: MachineHealthDto }) {
  const colors = useChartColors();
  const options = useMemo(
    () => vibrationTrendOptions(series, machine.warn_mm_s, machine.alarm_mm_s, colors),
    [series, machine, colors],
  );
  const medians = machine.history.filter((day) => day.vib_median_mm_s !== null);
  const first = medians.at(0)?.vib_median_mm_s;
  const last = medians.at(-1)?.vib_median_mm_s;
  const summary =
    first === undefined || first === null || last === undefined || last === null
      ? `Vibration readings every 10 minutes. The warning level is ${machine.warn_mm_s} mm/s.`
      : `The daily median vibration went from ${first.toFixed(1)} to ${last.toFixed(1)} mm/s ` +
        `over these days. The warning level is ${machine.warn_mm_s} mm/s and the alarm level ` +
        `${machine.alarm_mm_s} mm/s.`;

  return (
    <div className="mt-4">
      <ChartPanel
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
    </div>
  );
}

function Loading() {
  return (
    <div
      aria-busy="true"
      aria-label="Loading"
      className="h-40 animate-pulse rounded-panel bg-rule/60"
    />
  );
}

function LoadError({ error }: { error: Error }) {
  return (
    <p
      role="alert"
      className="max-w-measure rounded-panel border border-brick bg-paper p-4 text-brick"
    >
      {error instanceof ApiError ? error.message : SERVER_UNREACHABLE}
    </p>
  );
}
