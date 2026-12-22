import type { MvDayDto } from "../api/types";
import { formatPlantDate, plantMidnight } from "../lib/format";

const STATE_WORDS: Record<MvDayDto["state"], string> = {
  checking: "Checking",
  holds: "Holds",
  drifts: "Drifts",
  not_applicable: "No production",
};

// Checking is a Lichen outline, Holds solid Field, Drifts Brick with hatching (DESIGN.md 9).
const STATE_STYLES: Record<MvDayDto["state"], string> = {
  checking: "border border-lichen bg-paper",
  holds: "bg-field",
  drifts:
    "border border-brick bg-[repeating-linear-gradient(45deg,var(--color-brick)_0_2px,transparent_2px_5px)]",
  not_applicable: "bg-rule",
};

/** One cell per day for the guardrail state, each named with its date, state and reason. */
export function GuardrailTimeline({ days }: { days: MvDayDto[] }) {
  return (
    <div>
      <ol
        aria-label="Guardrail state by day"
        className="grid grid-cols-[repeat(auto-fit,minmax(9px,1fr))] gap-0.5"
      >
        {days.map((day) => {
          const label = cellLabel(day);
          return (
            <li
              key={day.date}
              aria-label={label}
              title={label}
              className={`h-8 rounded-[2px] ${STATE_STYLES[day.state]}`}
            />
          );
        })}
      </ol>
      {days.length > 1 && (
        <p aria-hidden className="mt-1 flex justify-between text-xs text-lichen">
          <span>{shortDate(days[0])}</span>
          <span>{shortDate(days[days.length - 1])}</span>
        </p>
      )}
      <ul aria-hidden className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-lichen">
        {(["checking", "holds", "drifts", "not_applicable"] as const).map((state) => (
          <li key={state} className="flex items-center gap-1.5">
            <span className={`inline-block h-3 w-2.5 rounded-[1px] ${STATE_STYLES[state]}`} />
            {STATE_WORDS[state]}
          </li>
        ))}
      </ul>
    </div>
  );
}

/** "2 February": the weekday has no room under the first cell. */
function shortDate(day: MvDayDto): string {
  return formatPlantDate(plantMidnight(day.date)).split(" ").slice(1).join(" ");
}

function cellLabel(day: MvDayDto): string {
  const date = formatPlantDate(plantMidnight(day.date));
  // A weekly off's reason only repeats "no production", so it is left out.
  const reasons = day.state === "not_applicable" ? [] : day.reasons;
  const reason = reasons.length > 0 ? `. ${reasons.join(" ")}` : "";
  return `${date}: ${STATE_WORDS[day.state]}${reason}`;
}
