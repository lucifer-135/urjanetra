import { useId } from "react";

export type Span = "day" | "week";
export type DateRange = { date: string; span: Span };

type RangePickerProps = {
  range: DateRange;
  /** The story's first and latest days (YYYY-MM-DD); the future cannot be picked. */
  minDate: string;
  maxDate: string;
  onChange: (range: DateRange) => void;
};

/** A day, or the week of 7 days that ends on it. */
export function RangePicker({ range, minDate, maxDate, onChange }: RangePickerProps) {
  const dateId = useId();
  return (
    <div className="flex flex-wrap items-end gap-4">
      <fieldset className="flex rounded-control border border-rule bg-paper">
        <legend className="sr-only">Show</legend>
        {(["day", "week"] as const).map((span) => (
          <label
            key={span}
            className={`flex min-h-11 cursor-pointer items-center px-4 text-sm font-medium ${
              range.span === span ? "bg-forest text-paper" : "text-forest hover:bg-mist"
            }`}
          >
            <input
              type="radio"
              name="span"
              value={span}
              checked={range.span === span}
              onChange={() => onChange({ ...range, span })}
              className="sr-only"
            />
            {span === "day" ? "One day" : "Week to this day"}
          </label>
        ))}
      </fieldset>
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
