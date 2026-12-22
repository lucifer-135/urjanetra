import { useQuery } from "@tanstack/react-query";
import { useSearchParams } from "react-router";
import { ApiError, apiGet, SERVER_UNREACHABLE } from "../api/client";
import { clockQuery, usePlant, useSim } from "../api/queries";
import type { MvDayDto } from "../api/types";
import { ModelQuality } from "../components/ModelQuality";
import { RecordCheck } from "../components/RecordCheck";
import { ReportHeader } from "../components/ReportHeader";
import { SavingsTotals, type SavingsTotalsValues } from "../components/SavingsTotals";
import { formatKwh, formatPlantDate, plantMidnight } from "../lib/format";
import { monthBounds, monthName, reportMonth } from "../lib/reports";
import { PanelSkeleton } from "../components/Skeleton";
import { SortableHeader } from "../components/SortableHeader";
import { useTableSort } from "../lib/sort";

/** The monthly verified-savings report, printable (PRD.md F17; DECISIONS.md D26). */
export function SavingsReportPage() {
  const simQuery = useSim();
  const plant = usePlant();
  const sim = simQuery.data;
  const [params, setParams] = useSearchParams();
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

  const error = simQuery.error ?? plant.error ?? days.error ?? summary.error;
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
  if (
    sim === undefined ||
    plant.data === undefined ||
    days.data === undefined ||
    summary.data === undefined
  ) {
    return <PanelSkeleton label="Loading" />;
  }

  const month = reportMonth(params.get("month"), sim.date);
  const { from, to } = monthBounds(month);
  const monthDays = days.data.filter((day) => day.date >= from && day.date <= to);
  return (
    <article className="space-y-8">
      <ReportHeader
        title="Verified savings report"
        plantName={plant.data.name}
        sim={sim}
        month={month}
        onMonth={(chosen) => setParams({ month: chosen }, { preventScrollReset: true })}
        csvPath="/api/export/savings.csv"
      />
      {monthDays.length === 0 ? (
        <p className="max-w-[72ch] text-lichen">
          No day of {monthName(month)} has been verified yet. Savings are verified from week 5, once
          the baseline has been learned, and each day at 06:00 the next morning.
        </p>
      ) : (
        <>
          <SavingsTotals summary={monthTotals(monthDays)} />
          <DaysTable days={monthDays} caption={`Verified days in ${monthName(month)}`} />
        </>
      )}
      {summary.data.model_quality !== null && <ModelQuality quality={summary.data.model_quality} />}
      <RecordCheck />
    </article>
  );
}

/** Totals over the month's counted days, like the Savings screen's over the whole story. */
function monthTotals(days: MvDayDto[]): SavingsTotalsValues {
  const counted = days.filter((day) => day.counted);
  const sum = (value: (day: MvDayDto) => number) =>
    counted.reduce((total, day) => total + value(day), 0);
  return {
    avoided_kwh: sum((day) => day.avoided_kwh),
    energy_saving_inr: sum((day) => day.energy_saving_inr),
    tod_saving_inr: sum((day) => day.tod_saving_inr),
    kg_co2_avoided: sum((day) => day.kg_co2_avoided),
    counted_days: counted.length,
    verified_days: days.length,
  };
}

function DaysTable({ days, caption }: { days: MvDayDto[]; caption: string }) {
  const { rows, sort, toggle } = useTableSort(days, {
    day: (day) => day.date,
    baseline: (day) => day.adjusted_baseline_kwh,
    actual: (day) => day.actual_kwh,
    avoided: (day) => day.avoided_kwh,
    counted: (day) => (day.counted ? 1 : 0),
  });
  const header = { sort, onSort: toggle, className: "py-2" };
  return (
    <section className="space-y-3">
      <h2 className="font-display text-[21px] leading-7 font-semibold">Each verified day</h2>
      {/* Phones scroll the table sideways instead of the page. */}
      <div className="overflow-x-auto print:overflow-visible">
        <table className="w-full text-sm">
          <caption className="sr-only">{caption}</caption>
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
              <tr key={day.date} className="border-b border-rule align-top">
                <td className="py-1">{formatPlantDate(plantMidnight(day.date))}</td>
                <td className="py-1 text-right">{formatKwh(day.adjusted_baseline_kwh)}</td>
                <td className="py-1 text-right">{formatKwh(day.actual_kwh)}</td>
                <td className="py-1 text-right">{formatKwh(day.avoided_kwh)}</td>
                <td className="py-1 pl-4">
                  {day.counted ? (
                    "Counted"
                  ) : (
                    <>
                      Not counted
                      {day.reasons.length > 0 && (
                        <span className="block text-lichen">{day.reasons.join(" ")}</span>
                      )}
                    </>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
