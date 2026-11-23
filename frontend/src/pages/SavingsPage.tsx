import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";
import { Link } from "react-router";
import { ApiError, apiGet, SERVER_UNREACHABLE } from "../api/client";
import { clockQuery, useSim } from "../api/queries";
import type { MvDayDto } from "../api/types";
import { ChartPanel } from "../charts/ChartPanel";
import { mvOptions } from "../charts/options/mv";
import { GuardrailTimeline } from "../components/GuardrailTimeline";
import { ModelQuality } from "../components/ModelQuality";
import { SavingsTotals } from "../components/SavingsTotals";
import { formatKwh, formatPlantDate, plantMidnight } from "../lib/format";
import { PanelSkeleton } from "../components/Skeleton";
import { SortableHeader } from "../components/SortableHeader";
import { useTableSort } from "../lib/sort";

const FIRST_IMPROVEMENT_WEEK = 5;

/** The verified saving: daily energy against the baseline, guardrails, totals (DESIGN.md 8.7). */
export function SavingsPage() {
  const simQuery = useSim();
  const sim = simQuery.data;
  const days = useQuery({
    ...clockQuery(sim, "mv-days"),
    enabled: sim !== undefined,
    queryFn: () => apiGet("/api/mv/days", { query: { as_of: sim?.now_ts } }),
  });
  const summary = useQuery({
    ...clockQuery(sim, "mv-summary"),
    enabled: sim !== undefined,
    queryFn: () => apiGet("/api/mv/summary", { query: { as_of: sim?.now_ts } }),
  });

  const error = simQuery.error ?? days.error ?? summary.error;
  if (error !== null) {
    return (
      <p
        role="alert"
        className="max-w-[72ch] rounded-panel border border-brick bg-paper p-4 text-brick"
      >
        {error instanceof ApiError ? error.message : SERVER_UNREACHABLE}
      </p>
    );
  }
  if (sim === undefined || days.data === undefined || summary.data === undefined) {
    return <PanelSkeleton label="Loading" />;
  }

  const weeks =
    sim.week > FIRST_IMPROVEMENT_WEEK
      ? `weeks ${FIRST_IMPROVEMENT_WEEK} to ${sim.week}`
      : `week ${FIRST_IMPROVEMENT_WEEK}`;
  return (
    <div className="space-y-8">
      <div>
        <h1 className="font-display text-[24px] leading-8 font-semibold md:text-[36px] md:leading-[44px]">
          Verified savings, {weeks}
        </h1>
        <p className="mt-2 text-lichen">
          Monthly reports to print or save as PDF:{" "}
          <Link
            to="/reports/savings"
            className="font-medium text-field underline hover:decoration-2"
          >
            verified savings
          </Link>{" "}
          and{" "}
          <Link
            to="/reports/carbon"
            className="font-medium text-field underline hover:decoration-2"
          >
            carbon
          </Link>
          . For a loan application under the ADEETIE scheme:{" "}
          <Link
            to="/reports/adeetie"
            className="font-medium text-field underline hover:decoration-2"
          >
            energy-efficiency loan pack
          </Link>
          .
        </p>
      </div>
      {days.data.length === 0 ? (
        <p className="max-w-[72ch] text-lichen">
          Savings are verified from week 5, once the baseline has been learned. Each day is verified
          at 06:00 the next morning, when its night shift ends.
        </p>
      ) : (
        <>
          <DailyChart days={days.data} />
          <section>
            <h2 className="mb-3 font-display text-[21px] leading-7 font-semibold">Guardrails</h2>
            <GuardrailTimeline days={days.data} />
          </section>
          <SavingsTotals summary={summary.data} />
        </>
      )}
      {summary.data.model_quality !== null && <ModelQuality quality={summary.data.model_quality} />}
    </div>
  );
}

function DailyChart({ days }: { days: MvDayDto[] }) {
  const options = useMemo(() => mvOptions(days), [days]);
  const counted = days.filter((day) => day.counted);
  const actual = counted.reduce((sum, day) => sum + day.actual_kwh, 0);
  const baseline = counted.reduce((sum, day) => sum + day.adjusted_baseline_kwh, 0);
  const summary =
    `${counted.length} of ${days.length} verified days are counted. On those days the plant ` +
    `used ${formatKwh(actual)} against an adjusted baseline of ${formatKwh(baseline)}.`;

  const { rows, sort, toggle } = useTableSort(days, {
    day: (day) => day.date,
    baseline: (day) => day.adjusted_baseline_kwh,
    actual: (day) => day.actual_kwh,
    avoided: (day) => day.avoided_kwh,
    counted: (day) => (day.counted ? 1 : 0),
  });
  const header = { sort, onSort: toggle, className: "py-2" };
  return (
    <ChartPanel
      title="Plant energy per day against the adjusted baseline, kWh"
      summary={summary}
      options={options}
      table={
        <table className="w-full min-w-[560px] text-sm">
          <caption className="sr-only">Verified energy by day</caption>
          <thead className="text-left text-lichen">
            <tr className="border-b border-rule">
              <SortableHeader label="Day" sortKey="day" {...header} />
              <SortableHeader label="Adjusted baseline" sortKey="baseline" numeric {...header} />
              <SortableHeader label="Actual" sortKey="actual" numeric {...header} />
              <SortableHeader label="Avoided" sortKey="avoided" numeric {...header} />
              <SortableHeader label="Counted" sortKey="counted" {...header} className="py-2 pl-4" />
            </tr>
          </thead>
          <tbody>
            {rows.map((day) => (
              <tr key={day.date} className="border-b border-rule">
                <td className="py-1">{formatPlantDate(plantMidnight(day.date))}</td>
                <td className="py-1 text-right">{formatKwh(day.adjusted_baseline_kwh)}</td>
                <td className="py-1 text-right">{formatKwh(day.actual_kwh)}</td>
                <td className="py-1 text-right">{formatKwh(day.avoided_kwh)}</td>
                <td className="py-1 pl-4">{day.counted ? "Counted" : "Not counted"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      }
    />
  );
}
