import { Check, X } from "lucide-react";
import type { ConstraintReportDto } from "../api/types";
import { checkLabel } from "../lib/recommendations";

/** The hard limits a recommendation was checked against, each with a word and an icon. */
export function ConstraintChecklist({ report }: { report: ConstraintReportDto }) {
  if (report.results.length === 0) {
    return <p className="text-lichen">No production limits apply to this change.</p>;
  }
  return (
    <ul aria-label="Limits checked" className="space-y-2">
      {report.results.map((result) => (
        <li key={result.name} className="flex gap-2">
          {result.passed ? (
            <Check role="img" aria-label="Met" size={20} className="mt-0.5 shrink-0 text-field" />
          ) : (
            <X role="img" aria-label="Not met" size={20} className="mt-0.5 shrink-0 text-brick" />
          )}
          <div>
            <p className={result.passed ? "font-medium" : "font-medium text-brick"}>
              {checkLabel(result.name)}
            </p>
            <p className="text-sm text-lichen">{result.message}</p>
          </div>
        </li>
      ))}
    </ul>
  );
}
