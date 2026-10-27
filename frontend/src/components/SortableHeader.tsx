import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react";
import type { SortState } from "../lib/sort";

type SortableHeaderProps<K extends string> = {
  label: string;
  sortKey: K;
  sort: SortState<K>;
  onSort: (key: K) => void;
  /** Number columns are right-aligned, like their cells. */
  numeric?: boolean;
  className?: string;
};

/**
 * A column header that sorts its table (DESIGN.md section 9). The arrow shows the order; the
 * header's aria-sort says it to screen readers. A column not in use shows a faint double arrow.
 */
export function SortableHeader<K extends string>({
  label,
  sortKey,
  sort,
  onSort,
  numeric = false,
  className = "",
}: SortableHeaderProps<K>) {
  const direction = sort?.key === sortKey ? sort.direction : undefined;
  const Arrow =
    direction === "ascending" ? ArrowUp : direction === "descending" ? ArrowDown : ArrowUpDown;
  return (
    <th scope="col" aria-sort={direction} className={`${numeric ? "text-right" : ""} ${className}`}>
      <button
        type="button"
        onClick={() => onSort(sortKey)}
        className={`inline-flex min-h-6 cursor-pointer items-center gap-1 font-medium hover:text-forest ${
          numeric ? "flex-row-reverse" : ""
        } ${direction === undefined ? "" : "text-forest"}`}
      >
        {label}
        <Arrow
          aria-hidden
          size={14}
          className={`print:hidden ${direction === undefined ? "opacity-40" : ""}`}
        />
      </button>
    </th>
  );
}
