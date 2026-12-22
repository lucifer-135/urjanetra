import { ChevronRight } from "lucide-react";
import { usePlant } from "../api/queries";
import type { RecommendationDto } from "../api/types";
import { formatInr } from "../lib/format";
import { categoryOf, STATUS_WORDS, tabOf, targetName } from "../lib/recommendations";

type RecommendationRowProps = {
  rec: RecommendationDto;
  selected: boolean;
  onSelect: () => void;
};

/** One recommendation in the list; the selected one is tinted and points at its detail. */
export function RecommendationRow({ rec, selected, onSelect }: RecommendationRowProps) {
  const plant = usePlant().data;
  const status = tabOf(rec.status) === "decided" || rec.status === "blocked";
  return (
    <button
      type="button"
      aria-current={selected}
      onClick={onSelect}
      className={`flex w-full items-center gap-3 px-4 py-3.5 text-left active:scale-100 md:px-5 ${
        selected ? "bg-field-tint" : "hover:bg-mist"
      }`}
    >
      <span className="min-w-0 flex-1">
        <span className="block font-medium">{rec.title}</span>
        {rec.target !== null && (
          <span className="block text-sm text-lichen">{targetName(rec.target, plant)}</span>
        )}
        <span className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
          <span className={rec.expected_inr_per_day > 0 ? "font-medium text-field" : ""}>
            {rec.expected_inr_per_day > 0
              ? `${formatInr(rec.expected_inr_per_day)} per day`
              : "No energy saving"}
          </span>
          <span className="text-lichen">{categoryOf(rec.action_code)}</span>
          {/* The other tabs' names already say the status. */}
          {status && (
            <span className="rounded-chip border border-rule bg-paper px-1.5 text-xs leading-5 text-lichen">
              {STATUS_WORDS[rec.status]}
            </span>
          )}
        </span>
      </span>
      <ChevronRight
        aria-hidden
        size={18}
        className={`shrink-0 ${selected ? "text-field" : "text-rule"}`}
      />
    </button>
  );
}
