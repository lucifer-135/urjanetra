import type { DemandSummaryDto } from "../api/types";
import { formatInr, formatPlantDate, formatPlantTime, plantMidnight } from "../lib/format";
import { type GlossaryName } from "../lib/glossary";
import { Term } from "./Term";

const kva = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });

function formatKva(value: number): string {
  return `${kva.format(value)} kVA`;
}

// Rounded down: rounding to the nearest would show 0.946 as "0.95", the alert level itself, beside
// a warning that the power factor was below 0.95. The small epsilon keeps 0.95 itself at 0.95.
function formatPowerFactor(value: number | null): string {
  return value === null ? "Not reported" : (Math.floor(value * 100 + 1e-9) / 100).toFixed(2);
}

/** The incomer's power factor and highest 15-minute kVA demand, which set part of the bill. */
export function PowerFactorDemand({ summary }: { summary: DemandSummaryDto }) {
  return (
    <section aria-labelledby="power-factor-demand" className="space-y-3">
      <h2 id="power-factor-demand" className="font-display text-[21px] leading-7 font-semibold">
        Power factor and maximum demand
      </h2>
      {summary.power_factor === null || summary.max_kva === null || summary.max_kva_ts === null ? (
        <p className="max-w-[72ch] text-lichen">
          The incomer meter does not report reactive power for this period, so the power factor and
          the kVA demand are not known.
        </p>
      ) : (
        <Figures summary={summary} maxKva={summary.max_kva} maxKvaTs={summary.max_kva_ts} />
      )}
      {summary.days.length > 1 && <DaysTable summary={summary} />}
      <p className="max-w-[80ch] text-sm text-lichen">
        Many DISCOMs bill the month's highest 15-minute demand in kVA, and some bill energy in kVAh.
        Both rise when the power factor falls, even if the kW stay the same. The demand target and
        the demand charge of {formatInr(summary.demand_charge_inr_per_kva_month)} per kVA a month
        are team assumptions.
      </p>
    </section>
  );
}

function Figures({
  summary,
  maxKva,
  maxKvaTs,
}: {
  summary: DemandSummaryDto;
  maxKva: number;
  maxKvaTs: number;
}) {
  const lowPowerFactor =
    summary.power_factor !== null && summary.power_factor < summary.alert_power_factor;
  const aboveTarget = maxKva > summary.target_kva;
  const figures: { label: string; value: string; term?: GlossaryName }[] = [
    {
      label: "Power factor",
      value: formatPowerFactor(summary.power_factor),
      term: "powerFactor",
    },
    { label: "Highest 15-minute demand", value: formatKva(maxKva), term: "kva" },
    { label: "Maximum demand target", value: formatKva(summary.target_kva) },
  ];
  return (
    <>
      <dl className="grid grid-cols-2 gap-x-6 gap-y-4 md:grid-cols-3">
        {figures.map((figure) => (
          <div key={figure.label}>
            <dt className="text-sm text-lichen">
              {figure.term === undefined ? (
                figure.label
              ) : (
                <Term name={figure.term}>{figure.label}</Term>
              )}
            </dt>
            <dd className="font-display text-[24px] leading-8 font-semibold">{figure.value}</dd>
          </div>
        ))}
      </dl>
      <p className="text-sm text-lichen">
        The highest block ended at {formatPlantTime(maxKvaTs + 15 * 60)} on{" "}
        {formatPlantDate(maxKvaTs)}.
      </p>
      {lowPowerFactor || aboveTarget ? (
        <ul className="max-w-[72ch] list-disc space-y-1 pl-5 text-brick">
          {lowPowerFactor && (
            <li>
              The power factor was below {summary.alert_power_factor.toFixed(2)}. The APFC panel may
              not be switching its capacitors in.
            </li>
          )}
          {aboveTarget && (
            <li>
              A 15-minute block reached {formatKva(maxKva)}, above the{" "}
              {formatKva(summary.target_kva)} target. The month's highest block sets the demand
              charge, so this adds about{" "}
              {formatInr((maxKva - summary.target_kva) * summary.demand_charge_inr_per_kva_month)}{" "}
              to the month's bill.
            </li>
          )}
        </ul>
      ) : (
        <p className="max-w-[72ch]">Both stayed within their limits.</p>
      )}
    </>
  );
}

function DaysTable({ summary }: { summary: DemandSummaryDto }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full max-w-[560px] text-sm">
        <caption className="sr-only">Power factor and highest demand by day</caption>
        <thead className="text-left text-lichen">
          <tr className="border-b border-rule">
            <th scope="col" className="py-2 font-medium">
              Day
            </th>
            <th scope="col" className="py-2 text-right font-medium">
              Power factor
            </th>
            <th scope="col" className="py-2 text-right font-medium">
              Highest 15-minute demand
            </th>
          </tr>
        </thead>
        <tbody>
          {summary.days.map((day) => (
            <tr key={day.date} className="border-b border-rule">
              <th scope="row" className="py-2 pr-4 text-left font-normal">
                {formatPlantDate(plantMidnight(day.date))}
              </th>
              <td className="py-2 text-right">{formatPowerFactor(day.power_factor)}</td>
              <td className="py-2 text-right">
                {day.max_kva === null ? "Not reported" : formatKva(day.max_kva)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
