import { useQuery } from "@tanstack/react-query";
import { useId, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router";
import { ApiError, apiGet, SERVER_UNREACHABLE } from "../api/client";
import { simQueryKey, usePlant, useSim } from "../api/queries";
import type { CarbonReportDto, CarbonWeekDto } from "../api/types";
import { ProvenanceChip } from "../components/ProvenanceChip";
import { RecordCheck } from "../components/RecordCheck";
import { ReportHeader } from "../components/ReportHeader";
import { formatKwh, formatPlantDate, plantMidnight } from "../lib/format";
import { monthBounds, reportMonth } from "../lib/reports";

const TREND_TITLE = "kg CO₂ per tonne of liquid metal, by week";

/** The monthly carbon ledger, printable (PRD.md F17, F18; DECISIONS.md D26). */
export function CarbonReportPage() {
  const simQuery = useSim();
  const plant = usePlant();
  const sim = simQuery.data;
  const [params, setParams] = useSearchParams();
  // The generator's diesel is typed in, and counts once "Update" is pressed.
  const [diesel, setDiesel] = useState(0);
  const month = sim === undefined ? null : reportMonth(params.get("month"), sim.date);

  const report = useQuery({
    queryKey: simQueryKey(sim, "carbon", month, diesel),
    enabled: month !== null,
    queryFn: () => {
      const { from, to } = monthBounds(month ?? "");
      return apiGet("/api/carbon", {
        query: { from, to, diesel_litres: diesel, as_of: sim?.now_ts },
      });
    },
  });

  const error = simQuery.error ?? plant.error ?? report.error;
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
    month === null ||
    report.data === undefined
  ) {
    return (
      <div
        aria-busy="true"
        aria-label="Loading"
        className="h-80 animate-pulse rounded-panel bg-rule/60"
      />
    );
  }

  return (
    <article className="space-y-8">
      <ReportHeader
        title="Carbon report"
        plantName={plant.data.name}
        sim={sim}
        month={month}
        onMonth={(chosen) => setParams({ month: chosen })}
        csvPath="/api/export/carbon.csv"
      />
      <Totals report={report.data} />
      <DieselInput litres={diesel} onChange={setDiesel} />
      <Trend weeks={report.data.weeks} />
      <RecordCheck />
    </article>
  );
}

function Totals({ report }: { report: CarbonReportDto }) {
  const totals = [
    { label: "CO₂ from electricity (Scope 2)", value: tonnes(report.scope2_kg) },
    { label: "CO₂ from diesel (Scope 1)", value: tonnes(report.scope1_kg) },
    { label: "Total CO₂", value: tonnes(report.scope1_kg + report.scope2_kg) },
    {
      label: "CO₂ per tonne of liquid metal",
      value: report.kg_per_t === null ? "No metal melted" : `${Math.round(report.kg_per_t)} kg`,
    },
  ];
  return (
    <section aria-labelledby="carbon-totals" className="space-y-3">
      <h2 id="carbon-totals" className="font-display text-[21px] leading-7 font-semibold">
        Emissions this month
      </h2>
      <dl className="grid grid-cols-2 gap-x-6 gap-y-4 md:grid-cols-4">
        {totals.map((total) => (
          <div key={total.label}>
            <dt className="text-sm text-lichen">{total.label}</dt>
            <dd className="font-display text-[24px] leading-8 font-semibold md:text-[32px] md:leading-10">
              {total.value}
            </dd>
          </div>
        ))}
      </dl>
      <p className="flex max-w-[80ch] flex-wrap items-center gap-2 text-sm text-lichen">
        <ProvenanceChip kind="simulated" />
        {formatKwh(report.kwh)} of electricity and {report.liquid_t.toFixed(1)} t of liquid metal.
        Scope 2 uses the CEA grid factor of {report.emission_kg_per_kwh} kg CO₂ per kWh; Scope 1
        uses {report.diesel_kg_per_litre} kg CO₂ per litre of diesel (IPCC default).
      </p>
    </section>
  );
}

function DieselInput({ litres, onChange }: { litres: number; onChange: (litres: number) => void }) {
  const fieldId = useId();
  const [text, setText] = useState(String(litres));
  const value = Number(text);
  const valid = text.trim() !== "" && Number.isFinite(value) && value >= 0;

  function submit(event: FormEvent) {
    event.preventDefault();
    if (valid) onChange(value);
  }

  return (
    <>
      <form onSubmit={submit} className="flex flex-wrap items-end gap-3 print:hidden">
        <div>
          <label htmlFor={fieldId} className="block text-sm text-lichen">
            Diesel burned by the generator, litres
          </label>
          <input
            id={fieldId}
            type="number"
            min={0}
            step="any"
            inputMode="decimal"
            value={text}
            onChange={(event) => setText(event.target.value)}
            className="min-h-11 w-40 rounded-control border border-rule bg-paper px-2 hover:border-lichen"
          />
        </div>
        <button
          type="submit"
          disabled={!valid}
          className="min-h-11 rounded-control bg-field px-4 font-medium text-paper disabled:opacity-50 not-disabled:hover:border-forest not-disabled:hover:bg-forest"
        >
          Update
        </button>
      </form>
      {/* The typed-in figure, as text, for the printed report. */}
      <p className="hidden print:block">Diesel burned by the generator: {litres} litres.</p>
    </>
  );
}

function Trend({ weeks }: { weeks: CarbonWeekDto[] }) {
  const highest = Math.max(1, ...weeks.map((week) => week.kg_per_t ?? 0));
  return (
    <section className="space-y-3">
      <h2 className="font-display text-[21px] leading-7 font-semibold">Intensity over time</h2>
      <table className="w-full max-w-[720px] text-sm">
        <caption className="sr-only">{TREND_TITLE}</caption>
        <thead className="text-left text-lichen">
          <tr className="border-b border-rule">
            <th scope="col" className="py-2 font-medium">
              Week
            </th>
            <th scope="col" className="py-2 text-right font-medium">
              kg CO₂ per tonne
            </th>
            <th scope="col" className="py-2 pl-4 font-medium">
              <span className="sr-only">Bar</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {weeks.map((week) => (
            <tr key={week.week} className="border-b border-rule">
              <td className="py-1">
                Week {week.week}, from {formatPlantDate(plantMidnight(week.from_date))}
              </td>
              <td className="py-1 text-right">
                {week.kg_per_t === null ? "No metal melted" : Math.round(week.kg_per_t)}
              </td>
              <td className="w-1/2 py-1 pl-4">
                <div
                  aria-hidden
                  className="h-3 rounded-chip bg-forest/70"
                  style={{ width: `${((week.kg_per_t ?? 0) / highest) * 100}%` }}
                />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="max-w-[72ch] text-sm text-lichen">
        Weeks 1 to 4 are the learning phase; the improvements start in week 5.
      </p>
    </section>
  );
}

function tonnes(kg: number): string {
  return `${(kg / 1000).toFixed(1)} t`;
}
