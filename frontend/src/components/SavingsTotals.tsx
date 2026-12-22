import type { MvSummaryDto } from "../api/types";
import { formatInrCompact, formatKwh } from "../lib/format";
import { ProvenanceChip } from "./ProvenanceChip";
import { Term } from "./Term";

export type SavingsTotalsValues = Pick<
  MvSummaryDto,
  | "avoided_kwh"
  | "energy_saving_inr"
  | "tod_saving_inr"
  | "kg_co2_avoided"
  | "counted_days"
  | "verified_days"
>;

/** Avoided energy, energy and Time-of-Day savings and CO2 over the counted days. */
export function SavingsTotals({ summary }: { summary: SavingsTotalsValues }) {
  const totals = [
    { label: "Avoided energy", value: formatKwh(summary.avoided_kwh) },
    { label: "Energy saving", value: formatInrCompact(summary.energy_saving_inr) },
    { label: "Time-of-Day saving", value: formatInrCompact(summary.tod_saving_inr) },
    { label: "CO₂ avoided", value: `${(summary.kg_co2_avoided / 1000).toFixed(1)} t` },
  ];
  return (
    <section aria-labelledby="totals-title" className="@container">
      <h2 id="totals-title" className="sr-only">
        Verified totals
      </h2>
      <dl className="grid grid-cols-2 gap-x-6 gap-y-4 @4xl:grid-cols-4 print:grid-cols-4">
        {totals.map((total) => (
          <div key={total.label}>
            <dt className="text-sm text-lichen">{total.label}</dt>
            <dd className="font-display text-[24px] leading-8 font-semibold md:text-[36px] md:leading-10 print:text-[24px] print:leading-8">
              {total.value}
            </dd>
          </div>
        ))}
      </dl>
      <p className="mt-3 flex flex-wrap items-center gap-2 text-sm text-lichen">
        <ProvenanceChip kind="verified" />
        <span>
          Only days that passed the <Term name="guardrails">guardrails</Term> are counted.{" "}
          {summary.counted_days} of {summary.verified_days} verified days count so far.
        </span>
      </p>
    </section>
  );
}
