import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { ApiError, apiGet, SERVER_UNREACHABLE } from "../api/client";
import { clockQuery, usePlant, useSim } from "../api/queries";
import type { MvDayDto, RetrofitDto } from "../api/types";
import { ModelQuality } from "../components/ModelQuality";
import { ProvenanceChip } from "../components/ProvenanceChip";
import { RecordCheck } from "../components/RecordCheck";
import { PanelSkeleton } from "../components/Skeleton";
import {
  formatInr,
  formatKwh,
  formatPct,
  formatPlantDate,
  formatSec,
  formatSimClock,
  plantMidnight,
} from "../lib/format";

// ADEETIE (Bureau of Energy Efficiency, FY2025-26 to FY2027-28) asks for at least 10% verified
// energy savings, and pays 5% a year of a micro or small unit's loan interest, 3% for a medium
// unit. Sources: beeindia.gov.in/adeetie.php and adeetie.beeindia.gov.in/adeetie-scheme.
const REQUIRED_SAVING = 0.1;
const SMALL_UNIT_SUBVENTION = 0.05;
const MEDIUM_UNIT_SUBVENTION = 0.03;
// M&V learns the baseline from days 1 to 28.
const BASELINE_DAYS = 28;
const DAY_SECONDS = 86_400;

/** A printable pack for an ADEETIE loan application: verified saving and upgrades to finance. */
export function AdeetieReportPage() {
  const simQuery = useSim();
  const plant = usePlant();
  const sim = simQuery.data;
  const baselineEnd =
    sim === undefined
      ? undefined
      : plantMidnight(sim.date) + (BASELINE_DAYS + 1 - sim.day) * DAY_SECONDS;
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
  const baseline = useQuery({
    queryKey: ["baseline-kpis", baselineEnd],
    enabled: baselineEnd !== undefined,
    queryFn: () => apiGet("/api/kpis/summary", { query: { period: "month", as_of: baselineEnd } }),
  });
  const upgrades = useQuery({
    ...clockQuery(sim, "upgrades"),
    enabled: sim !== undefined,
    queryFn: () => apiGet("/api/upgrades", { query: { as_of: sim?.now_ts } }),
  });

  const error =
    simQuery.error ??
    plant.error ??
    days.error ??
    summary.error ??
    baseline.error ??
    upgrades.error;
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
    summary.data === undefined ||
    baseline.data === undefined ||
    upgrades.data === undefined
  ) {
    return <PanelSkeleton label="Loading" />;
  }

  return (
    <article className="space-y-8">
      <header className="space-y-4">
        <div>
          <h1 className="font-display text-[24px] leading-8 font-semibold md:text-[36px] md:leading-[44px]">
            Energy-efficiency loan pack (ADEETIE)
          </h1>
          <p className="mt-2 text-lichen">
            {plant.data.name}. Figures up to{" "}
            {formatSimClock(sim.day, sim.total_days, sim.date, sim.now_ts)}.
          </p>
        </div>
        <p className="max-w-[72ch]">
          The Bureau of Energy Efficiency's ADEETIE scheme helps small factories pay for
          energy-efficient equipment. It lowers the interest on the loan by{" "}
          {schemePct(SMALL_UNIT_SUBVENTION)} a year for micro and small units and{" "}
          {schemePct(MEDIUM_UNIT_SUBVENTION)} for medium units, when the plant shows at least{" "}
          {schemePct(REQUIRED_SAVING)} verified energy savings. This pack collects the plant's own
          measured figures for the application.
        </p>
        <div className="print:hidden">
          <button
            type="button"
            onClick={() => window.print()}
            className="inline-flex min-h-11 items-center rounded-control border border-forest px-4 font-medium text-forest hover:bg-forest/5"
          >
            Print or save as PDF
          </button>
        </div>
      </header>
      <MeasuredSaving days={days.data} baselineSec={baseline.data.energy_per_good_t} />
      {summary.data.model_quality !== null && <ModelQuality quality={summary.data.model_quality} />}
      <UpgradesToFinance retrofits={upgrades.data.retrofits} />
      <p className="flex max-w-[80ch] flex-wrap items-center gap-2 text-sm text-lichen">
        <ProvenanceChip kind="projected" />
        The Bureau of Energy Efficiency and the lending bank decide eligibility, and an empanelled
        energy auditor must check the savings. Upgrade costs are team assumptions until suppliers
        quote.
      </p>
      <RecordCheck />
    </article>
  );
}

function MeasuredSaving({ days, baselineSec }: { days: MvDayDto[]; baselineSec: number | null }) {
  const counted = days.filter((day) => day.counted);
  if (counted.length === 0) {
    return (
      <p className="max-w-[72ch] text-lichen">
        No day has been verified yet. Savings are verified from week 5, once the baseline has been
        learned, and each day at 06:00 the next morning.
      </p>
    );
  }
  const expected = counted.reduce((total, day) => total + day.adjusted_baseline_kwh, 0);
  const actual = counted.reduce((total, day) => total + day.actual_kwh, 0);
  const avoided = counted.reduce((total, day) => total + day.avoided_kwh, 0);
  const share = avoided / expected;
  const first = formatPlantDate(plantMidnight(counted[0].date));
  const last = formatPlantDate(plantMidnight(counted[counted.length - 1].date));
  const rows = [
    { label: "Baseline energy per tonne of good castings", value: formatSec(baselineSec) },
    { label: "Expected without the changes", value: formatKwh(expected) },
    { label: "Measured", value: formatKwh(actual) },
    { label: "Energy saved", value: `${formatKwh(avoided)} (${formatPct(share)})` },
  ];
  return (
    <section aria-labelledby="measured-saving" className="space-y-3">
      <h2 id="measured-saving" className="font-display text-[21px] leading-7 font-semibold">
        Measured energy saving
      </h2>
      <p className="max-w-[72ch] text-lichen">
        Over the {counted.length} verified days that count, from {first} to {last}. The expected
        energy comes from the baseline learned in days 1 to {BASELINE_DAYS}, adjusted for each day's
        output and product mix. A day counts only if output and rejects held.
      </p>
      <table className="w-full max-w-[640px] text-sm">
        <caption className="sr-only">Measured energy saving</caption>
        <tbody>
          {rows.map((row) => (
            <tr key={row.label} className="border-b border-rule">
              <th scope="row" className="py-2 pr-4 text-left font-normal">
                {row.label}
              </th>
              <td className="py-2 text-right">{row.value}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="max-w-[72ch] font-medium">
        {share >= REQUIRED_SAVING
          ? `The verified saving of ${formatPct(share)} meets the scheme's requirement of at least ${schemePct(REQUIRED_SAVING)}.`
          : `The verified saving of ${formatPct(share)} is below the scheme's requirement of at least ${schemePct(REQUIRED_SAVING)}.`}
      </p>
    </section>
  );
}

function UpgradesToFinance({ retrofits }: { retrofits: RetrofitDto[] }) {
  const total = retrofits.reduce((sum, option) => sum + option.cost_inr, 0);
  const saving = retrofits.reduce((sum, option) => sum + option.saving_inr_per_year, 0);
  return (
    <section aria-labelledby="upgrades-to-finance" className="space-y-3">
      <h2 id="upgrades-to-finance" className="font-display text-[21px] leading-7 font-semibold">
        Upgrades to finance
      </h2>
      <div className="overflow-x-auto print:overflow-visible">
        <table className="w-full min-w-[480px] text-sm">
          <caption className="sr-only">Upgrades to finance</caption>
          <thead className="text-left text-lichen">
            <tr className="border-b border-rule">
              <th scope="col" className="py-2 font-medium">
                Upgrade
              </th>
              <th scope="col" className="py-2 text-right font-medium">
                Cost
              </th>
              <th scope="col" className="py-2 text-right font-medium">
                Money saved per year
              </th>
            </tr>
          </thead>
          <tbody>
            {retrofits.map((option) => (
              <tr key={option.code} className="border-b border-rule">
                <th scope="row" className="py-2 pr-4 text-left font-normal">
                  {option.name}
                </th>
                <td className="py-2 text-right">{formatInr(option.cost_inr)}</td>
                <td className="py-2 text-right">{formatInr(option.saving_inr_per_year)}</td>
              </tr>
            ))}
            <tr className="border-b border-rule font-medium">
              <th scope="row" className="py-2 pr-4 text-left">
                All upgrades
              </th>
              <td className="py-2 text-right">{formatInr(total)}</td>
              <td className="py-2 text-right">{formatInr(saving)}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p className="max-w-[72ch]">
        On a loan of {formatInr(total)} for all the upgrades, the scheme's{" "}
        {schemePct(SMALL_UNIT_SUBVENTION)} interest support for a micro or small unit is worth about{" "}
        {formatInr(Math.round(total * SMALL_UNIT_SUBVENTION))} in the first year, before any
        repayment. The{" "}
        <Link to="/upgrades" className="font-medium text-field underline hover:decoration-2">
          Upgrades screen
        </Link>{" "}
        shows how each figure was worked out.
      </p>
    </section>
  );
}

/** The scheme's own round percentages: 10%, 5%, 3%. */
function schemePct(fraction: number): string {
  return `${Math.round(fraction * 100)}%`;
}
