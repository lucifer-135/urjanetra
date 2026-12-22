import { useId } from "react";
import { Segmented } from "./Segmented";

export type Span = "day" | "week";
export type DateRange = { date: string; span: Span };

type RangePickerProps = {
  range: DateRange;
  /** The story's first and latest days (YYYY-MM-DD); the future cannot be picked. */
  minDate: string;
  maxDate: string;
  onChange: (range: DateRange) => void;
};

const SPANS = [
  { value: "day", label: "One day" },
  { value: "week", label: "Week to this day" },
] as const;

/** A day, or the week of 7 days that ends on it. */
export function RangePicker({ range, minDate, maxDate, onChange }: RangePickerProps) {
  const dateId = useId();
  return (
    <div className="flex flex-wrap items-end gap-3">
      <Segmented
        legend="Show"
        options={SPANS}
        value={range.span}
        onChange={(span) => onChange({ ...range, span })}
      />
      <div>
        <label htmlFor={dateId} className="block text-sm text-lichen">
          {range.span === "day" ? "Day" : "Week ending"}
        </label>
        <input
          id={dateId}
          type="date"
          value={range.date}
          min={minDate}
          max={maxDate}
          onChange={(event) => {
            const date = event.target.value;
            if (date >= minDate && date <= maxDate) onChange({ ...range, date });
          }}
          className="min-h-11 rounded-control border border-rule bg-paper px-2 hover:border-lichen"
        />
      </div>
    </div>
  );
}
