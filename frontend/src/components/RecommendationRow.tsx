import { usePlant } from "../api/queries";
import type { RecommendationDto } from "../api/types";
import { formatInr } from "../lib/format";
import { categoryOf, STATUS_WORDS, targetName } from "../lib/recommendations";

type RecommendationRowProps = {
  rec: RecommendationDto;
  selected: boolean;
  onSelect: () => void;
};

/** One recommendation in the list; the selected one has a Forest marker on its left edge. */
export function RecommendationRow({ rec, selected, onSelect }: RecommendationRowProps) {
  const plant = usePlant().data;
  return (
    <button
      type="button"
      aria-current={selected}
      onClick={onSelect}
      className={`block w-full border-t border-rule py-3 pr-3 pl-4 text-left hover:bg-paper active:scale-100 ${
        selected ? "border-l-[3px] border-l-forest bg-paper pl-[13px]" : ""
      }`}
    >
      <span className="block font-medium">{rec.title}</span>
      {rec.target !== null && (
        <span className="block text-sm text-lichen">{targetName(rec.target, plant)}</span>
      )}
      <span className="mt-1 flex flex-wrap items-center justify-between gap-x-3 text-sm">
        <span>
          {rec.expected_inr_per_day > 0
            ? `${formatInr(rec.expected_inr_per_day)} per day`
            : "No energy saving"}
        </span>
        <span className="text-lichen">{categoryOf(rec.action_code)}</span>
      </span>
      <span className="mt-1 inline-block rounded-chip border border-rule px-1.5 text-xs text-lichen">
        {STATUS_WORDS[rec.status]}
      </span>
    </button>
  );
}
