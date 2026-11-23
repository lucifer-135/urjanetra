import type { HeatDto } from "../api/types";
import { formatKwh, formatPct, formatSec } from "../lib/format";
import { ProvenanceChip } from "./ProvenanceChip";

type ScrapGrade = HeatDto["scrap_grade"];

const GRADES: { grade: ScrapGrade; label: string }[] = [
  { grade: "clean", label: "Clean" },
  { grade: "mixed", label: "Mixed" },
  { grade: "rusty", label: "Rusty or oily" },
];

/** Two causes of extra melting energy that the meters alone do not show: scrap and superheat. */
export function ScrapAndTapping({ heats }: { heats: HeatDto[] }) {
  const grades = GRADES.map(({ grade, label }) => {
    const ofGrade = heats.filter((heat) => heat.scrap_grade === grade);
    const tonnes = ofGrade.reduce((sum, heat) => sum + heat.liquid_t, 0);
    const kwh = ofGrade.reduce((sum, heat) => sum + heat.kwh, 0);
    return { grade, label, heats: ofGrade.length, kwhPerT: tonnes > 0 ? kwh / tonnes : null };
  }).filter((row) => row.heats > 0);
  const clean = grades.find((row) => row.grade === "clean")?.kwhPerT ?? null;
  const superheat = heats.reduce((sum, heat) => sum + heat.superheat_kwh, 0);
  const furnaceKwh = heats.reduce((sum, heat) => sum + heat.kwh, 0);

  return (
    <section aria-labelledby="scrap-and-tapping" className="space-y-3">
      <h2 id="scrap-and-tapping" className="font-display text-[21px] leading-7 font-semibold">
        Scrap and tapping temperature
      </h2>
      <div className="overflow-x-auto">
        <table className="w-full max-w-[560px] text-sm">
          <caption className="sr-only">Energy per tonne by scrap grade</caption>
          <thead className="text-left text-lichen">
            <tr className="border-b border-rule">
              <th scope="col" className="py-2 font-medium">
                Scrap
              </th>
              <th scope="col" className="py-2 text-right font-medium">
                Heats
              </th>
              <th scope="col" className="py-2 text-right font-medium">
                kWh per tonne
              </th>
              <th scope="col" className="py-2 text-right font-medium">
                Against clean scrap
              </th>
            </tr>
          </thead>
          <tbody>
            {grades.map((row) => (
              <tr key={row.grade} className="border-b border-rule">
                <th scope="row" className="py-2 pr-4 text-left font-normal">
                  {row.label}
                </th>
                <td className="py-2 text-right">{row.heats}</td>
                <td className="py-2 text-right">{formatSec(row.kwhPerT)}</td>
                <td className="py-2 text-right">{againstClean(row.kwhPerT, clean, row.grade)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="max-w-[72ch]">
        Heating the metal above each alloy's target tapping temperature used {formatKwh(superheat)},{" "}
        {formatPct(furnaceKwh > 0 ? superheat / furnaceKwh : 0)} of the furnace energy in these
        heats. The tapping temperature is the metallurgist's decision, so UrjaNetra reports it but
        never recommends lowering it.
      </p>
      <p className="flex max-w-[80ch] flex-wrap items-center gap-2 text-sm text-lichen">
        <ProvenanceChip kind="simulated" />
        Rust and dirt must be heated and removed as slag. How much more energy rusty scrap needs is
        a team assumption from vendor and foundry guidance.
      </p>
    </section>
  );
}

function againstClean(kwhPerT: number | null, clean: number | null, grade: ScrapGrade): string {
  if (grade === "clean" || kwhPerT === null || clean === null) return "";
  const difference = Math.round(kwhPerT - clean);
  return `${difference >= 0 ? "+" : ""}${difference} kWh/t`;
}
