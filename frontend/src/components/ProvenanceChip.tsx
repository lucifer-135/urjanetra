import { Check } from "lucide-react";

/** Where a number came from (DESIGN.md section 3, principle 2). */
export type Provenance = "simulated" | "projected" | "verified" | "measured";

const LABELS: Record<Provenance, string> = {
  simulated: "Simulated",
  projected: "Projected",
  verified: "Verified in simulation",
  measured: "Measured",
};

const STYLES: Record<Provenance, string> = {
  simulated: "border-lichen text-lichen",
  projected: "border-dashed border-forest text-forest",
  verified: "border-field text-field",
  measured: "border-forest text-forest",
};

export function ProvenanceChip({ kind }: { kind: Provenance }) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-chip border px-1.5 py-0.5 text-xs leading-4 font-medium ${STYLES[kind]}`}
    >
      {kind === "verified" && <Check aria-hidden size={12} strokeWidth={2.5} />}
      {LABELS[kind]}
    </span>
  );
}
