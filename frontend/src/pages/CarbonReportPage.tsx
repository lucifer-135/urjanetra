import { useQuery } from "@tanstack/react-query";
import { useId, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router";
import { ApiError, apiGet, SERVER_UNREACHABLE } from "../api/client";
import { clockQuery, usePlant, useSim } from "../api/queries";
import type { CarbonReportDto, CarbonWeekDto, ProductCarbonDto } from "../api/types";
import { ProvenanceChip } from "../components/ProvenanceChip";
import { RecordCheck } from "../components/RecordCheck";
import { ReportHeader } from "../components/ReportHeader";
import { formatKwh, formatPlantDate, formatSec, plantMidnight } from "../lib/format";
import { monthBounds, reportMonth } from "../lib/reports";
import { PanelSkeleton } from "../components/Skeleton";

const TREND_TITLE = "kg CO₂ per tonne of liquid metal, by week";
const PRODUCTS_TITLE = "kg CO₂ per tonne of good castings, by product";
const wholeNumber = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });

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
    ...clockQuery(sim, "carbon", month, diesel),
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
    return <PanelSkeleton label="Loading" />;
  }

  return (
    <article className="space-y-8">
      <ReportHeader
        title="Carbon report"
        plantName={plant.data.name}
        sim={sim}
        month={month}
        onMonth={(chosen) => setParams({ month: chosen }, { preventScrollReset: true })}
        csvPath="/api/export/carbon.csv"
      />
      <Totals report={report.data} />
      <DieselInput litres={diesel} onChange={setDiesel} />
      <Products report={report.data} month={month} asOf={sim.now_ts} />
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

const PRODUCT_NAMES: Record<ProductCarbonDto["alloy"], string> = {
  grey: "Grey iron castings",
  sg: "SG iron castings",
};

/** Carbon per tonne of good castings by alloy, the figure export buyers ask suppliers for. */
function Products({
  report,
  month,
  asOf,
}: {
  report: CarbonReportDto;
  month: string;
  asOf: number;
}) {
  const { from, to } = monthBounds(month);
  const csv = `/api/export/heat-carbon.csv?${new URLSearchParams({ from, to, as_of: String(asOf) })}`;
  const goodT = report.products.reduce((sum, product) => sum + product.good_t, 0);
  const kwh = report.products.reduce((sum, p) => sum + p.melting_kwh + p.shared_kwh, 0);
  const kg = report.products.reduce((sum, p) => sum + p.scope1_kg + p.scope2_kg, 0);
  const rows = [
    ...report.products.map((product) => ({
      name: PRODUCT_NAMES[product.alloy],
      heats: product.heats,
      goodT: product.good_t,
      kwhPerT: product.kwh_per_good_t,
      kgPerT: product.kg_per_good_t,
    })),
    {
      name: "All castings",
      heats: report.products.reduce((sum, product) => sum + product.heats, 0),
      goodT,
      kwhPerT: goodT > 0 ? kwh / goodT : null,
      kgPerT: goodT > 0 ? kg / goodT : null,
    },
  ];
  return (
    <section aria-labelledby="carbon-products" className="space-y-3">
      <h2 id="carbon-products" className="font-display text-[21px] leading-7 font-semibold">
        Carbon per tonne of good castings
      </h2>
      {report.products.length === 0 ? (
        <p className="text-lichen">No heats were melted in this month yet.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full max-w-[720px] text-sm">
            <caption className="sr-only">{PRODUCTS_TITLE}</caption>
            <thead className="text-left text-lichen">
              <tr className="border-b border-rule">
                <th scope="col" className="py-2 font-medium">
                  Product
                </th>
                <th scope="col" className="py-2 text-right font-medium">
                  Heats
                </th>
                <th scope="col" className="py-2 text-right font-medium">
                  Good castings
                </th>
                <th scope="col" className="py-2 text-right font-medium">
                  Electricity per tonne
                </th>
                <th scope="col" className="py-2 text-right font-medium">
                  CO₂ per tonne
                </th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row, index) => (
                <tr
                  key={row.name}
                  className={index === rows.length - 1 ? "font-semibold" : "border-b border-rule"}
                >
                  <th scope="row" className="py-1 text-left font-[inherit]">
                    {row.name}
                  </th>
                  <td className="py-1 text-right">{row.heats}</td>
                  <td className="py-1 text-right">{row.goodT.toFixed(1)} t</td>
                  <td className="py-1 text-right">{formatSec(row.kwhPerT)}</td>
                  <td className="py-1 text-right">
                    {row.kgPerT === null
                      ? "No good castings"
                      : `${wholeNumber.format(row.kgPerT)} kg`}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="max-w-[80ch] text-sm text-lichen">
        Each heat carries the furnace energy it drew. The rest of the plant&apos;s electricity
        (compressor, sand plant, pumps and lights) and any diesel are shared by tonnes of liquid
        metal. Both alloys are assumed to give good castings at the same rate, because rejects are
        counted per shift. Export buyers ask suppliers for this figure, for example for the EU
        carbon border tax (CBAM).
      </p>
      <a
        href={csv}
        download
        className="inline-flex min-h-11 items-center rounded-control border border-forest px-4 font-medium text-forest hover:bg-forest/5 print:hidden"
      >
        Download heat-by-heat CSV
      </a>
    </section>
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
