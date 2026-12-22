import { useQuery } from "@tanstack/react-query";
import { FileText, PiggyBank } from "lucide-react";
import { useMemo } from "react";
import { Link } from "react-router";
import { apiGet } from "../api/client";
import { clockQuery, useSim } from "../api/queries";
import type { MvDayDto, MvSummaryDto } from "../api/types";
import { ChartPanel } from "../charts/ChartPanel";
import { mvOptions } from "../charts/options/mv";
import { BentoCard } from "../components/BentoCard";
import { CountUp } from "../components/CountUp";
import { GuardrailTimeline } from "../components/GuardrailTimeline";
import { LoadError } from "../components/LoadError";
import { ModelQuality } from "../components/ModelQuality";
import { PageHeader } from "../components/PageHeader";
import { Card, Panel } from "../components/Panel";
import { SavingsTotals } from "../components/SavingsTotals";
import { formatInr, formatKwh, formatPlantDate, plantMidnight } from "../lib/format";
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
  const title =
    sim === undefined || sim.week < FIRST_IMPROVEMENT_WEEK
      ? "Verified savings"
      : sim.week > FIRST_IMPROVEMENT_WEEK
        ? `Verified savings, weeks ${FIRST_IMPROVEMENT_WEEK} to ${sim.week}`
        : `Verified savings, week ${FIRST_IMPROVEMENT_WEEK}`;
  return (
    <div>
      <PageHeader title={title} actions={<ReportLinks />} />
      {error !== null ? (
        <LoadError error={error} />
      ) : days.data === undefined || summary.data === undefined ? (
        <PanelSkeleton label="Loading" />
      ) : (
        <div className="space-y-6">
          {days.data.length === 0 ? (
            <p className="max-w-[72ch] text-lichen">
              Savings are verified from week 5, once the baseline has been learned. Each day is
              verified at 06:00 the next morning, when its night shift ends.
            </p>
          ) : (
            <>
              <Totals summary={summary.data} />
              <DailyChart days={days.data} />
              <Panel
                title="Guardrails"
                description="One cell for each day. A day's saving counts only while output and rejects stay within their limits."
              >
                <GuardrailTimeline days={days.data} />
              </Panel>
            </>
          )}
          {summary.data.model_quality !== null && (
            <Card>
              <ModelQuality quality={summary.data.model_quality} />
            </Card>
          )}
        </div>
      )}
    </div>
  );
}

/** The one figure that Home and Overview also show, then the parts it is made of. */
function Totals({ summary }: { summary: MvSummaryDto }) {
  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
      <BentoCard title="Verified saving so far" icon={PiggyBank} tone="field">
        <p className="font-display text-[44px] leading-[52px] font-semibold tracking-[-0.01em]">
          <CountUp value={summary.energy_saving_inr + summary.tod_saving_inr} format={formatInr} />
        </p>
        <p className="mt-2 max-w-[44ch] text-paper/85">
          Less energy, and more of it used in cheaper hours, than the plant's own baseline.
        </p>
      </BentoCard>
      <Card>
        <SavingsTotals summary={summary} />
      </Card>
    </div>
  );
}

const REPORT_LINKS = [
  { to: "/reports/savings", label: "Savings report" },
  { to: "/reports/carbon", label: "Carbon report" },
  { to: "/reports/adeetie", label: "ADEETIE loan pack" },
];

function ReportLinks() {
  return (
    <nav aria-label="Reports to print or save as PDF" className="flex flex-wrap gap-2">
      {REPORT_LINKS.map((report) => (
        <Link
          key={report.to}
          to={report.to}
          className="inline-flex min-h-11 items-center gap-2 rounded-control border border-rule bg-paper px-3 font-medium text-forest sm:px-4 hover:border-lichen hover:bg-mist"
        >
          <FileText aria-hidden size={18} className="text-field" />
          {report.label}
        </Link>
      ))}
    </nav>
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
