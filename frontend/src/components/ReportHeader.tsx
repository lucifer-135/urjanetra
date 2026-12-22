import { useId } from "react";
import type { SimStatusDto } from "../api/types";
import { formatSimClock } from "../lib/format";
import { monthBounds, monthName, storyMonths } from "../lib/reports";
import { Button } from "./Button";

type ReportHeaderProps = {
  title: string;
  plantName: string;
  sim: SimStatusDto;
  month: string;
  onMonth: (month: string) => void;
  /** The report's CSV export, without the period. */
  csvPath: string;
};

const LINK_BUTTON =
  "inline-flex min-h-11 items-center rounded-control border border-rule bg-paper px-4 font-medium text-forest hover:border-lichen hover:bg-mist";

/**
 * A printable report's title and period, with the month picker, print and CSV download. The
 * controls are left out of print, so the saved PDF holds only the report (DECISIONS.md D26).
 */
export function ReportHeader({
  title,
  plantName,
  sim,
  month,
  onMonth,
  csvPath,
}: ReportHeaderProps) {
  const monthId = useId();
  const { from, to } = monthBounds(month);
  const csv = `${csvPath}?${new URLSearchParams({ from, to, as_of: String(sim.now_ts) })}`;
  return (
    <header className="space-y-4">
      <div>
        <h1 className="font-display text-[24px] leading-8 font-semibold md:text-[36px] md:leading-[44px]">
          {title}, {monthName(month)}
        </h1>
        <p className="mt-2 text-lichen">
          {plantName}. Figures up to {formatSimClock(sim.day, sim.total_days, sim.date, sim.now_ts)}
          .
        </p>
      </div>
      <div className="flex flex-wrap items-end gap-3 print:hidden">
        <div>
          <label htmlFor={monthId} className="block text-sm text-lichen">
            Month
          </label>
          <select
            id={monthId}
            value={month}
            onChange={(event) => onMonth(event.target.value)}
            className="min-h-11 rounded-control border border-rule bg-paper px-2 hover:border-lichen"
          >
            {storyMonths(sim.date).map((option) => (
              <option key={option} value={option}>
                {monthName(option)}
              </option>
            ))}
          </select>
        </div>
        <Button onClick={() => window.print()}>Print or save as PDF</Button>
        <a href={csv} download className={LINK_BUTTON}>
          Download CSV
        </a>
      </div>
    </header>
  );
}
