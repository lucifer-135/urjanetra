import type { ReactNode } from "react";
import type { MachineHealthDto, MotorHealthDayDto } from "../api/types";

// The simulator's learning phase, days 1-28 (backend domain/time.py LEARNING_DAYS).
const LEARNING_DAYS = 28;
// Estimates further out than this are shown without a number.
const ALARM_HORIZON_DAYS = 90;

type Assessed = Exclude<MotorHealthDayDto["state"], "learning">;

const STATE_WORDS: Record<Assessed, string> = {
  healthy: "Healthy",
  watch: "Watch",
  warning: "Warning",
  alarm: "Alarm",
};
const BAR_COLORS: Record<Assessed, string> = {
  healthy: "bg-field",
  watch: "bg-lichen",
  warning: "bg-brick",
  alarm: "bg-brick",
};

type MotorHealthRowProps = {
  machine: MachineHealthDto;
  /** The simulated day, for the learning-phase sentence. */
  day: number;
  /** The vibration chart, drawn by the page. */
  chart?: ReactNode;
  /** What the viewer can do from here, such as opening the repair. */
  actions?: ReactNode;
};

/** One motor: health score bar with its word, days to the alarm level, and its chart. */
export function MotorHealthRow({ machine, day, chart, actions }: MotorHealthRowProps) {
  const latest = machine.latest;
  return (
    <article
      aria-labelledby={`motor-${machine.motor_id}`}
      className="rounded-panel border border-rule bg-paper p-4 md:p-6 shadow-card"
    >
      <header className="flex flex-wrap items-baseline justify-between gap-2">
        <h2
          id={`motor-${machine.motor_id}`}
          className="font-display text-[21px] leading-7 font-semibold"
        >
          {machine.name}
        </h2>
        <p className="text-sm text-lichen">
          {machine.motor_id}, warning at {machine.warn_mm_s} mm/s, alarm at {machine.alarm_mm_s}{" "}
          mm/s
        </p>
      </header>
      {latest === null || latest.state === "learning" || latest.score === null ? (
        <p className="mt-3 text-lichen">
          Learning this motor's normal behaviour (day {Math.min(day, LEARNING_DAYS)} of{" "}
          {LEARNING_DAYS}).
        </p>
      ) : (
        <Assessment latest={latest} state={latest.state} score={latest.score} />
      )}
      {actions !== undefined && <div className="mt-4 flex flex-wrap gap-3">{actions}</div>}
      {chart !== undefined && chart !== null && (
        <div className="mt-5 border-t border-rule pt-4">{chart}</div>
      )}
    </article>
  );
}

function Assessment({
  latest,
  state,
  score,
}: {
  latest: MotorHealthDayDto;
  state: Assessed;
  score: number;
}) {
  const rounded = Math.round(score);
  return (
    <div className="mt-3 grid gap-3 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-center">
      <div>
        <div
          role="meter"
          aria-label="Health score"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={rounded}
          aria-valuetext={`${rounded} out of 100, ${STATE_WORDS[state]}`}
          className="h-2.5 w-full max-w-md overflow-hidden rounded-chip bg-rule"
        >
          <div className={`h-full ${BAR_COLORS[state]}`} style={{ width: `${rounded}%` }} />
        </div>
        {/* The state comes first: "0 Warning" would read as no warnings at all. */}
        <p className="mt-1 font-medium">
          {`${STATE_WORDS[state]}, health score ${rounded} of 100`}
        </p>
      </div>
      <div className="text-sm sm:text-right">
        <p>{daysToAlarm(latest, state)}</p>
        {latest.vib_median_mm_s !== null && (
          <p className="text-lichen">Vibration (median) {latest.vib_median_mm_s.toFixed(1)} mm/s</p>
        )}
      </div>
    </div>
  );
}

function daysToAlarm(latest: MotorHealthDayDto, state: Assessed): string {
  if (state === "alarm") return "At the alarm level";
  if (latest.days_to_alarm === null) return "Vibration is not rising";
  // A very slow rise extrapolates to years away; a countdown that long would read as a fault.
  if (latest.days_to_alarm > ALARM_HORIZON_DAYS) {
    return `No alarm expected in the next ${ALARM_HORIZON_DAYS} days`;
  }
  return `About ${Math.round(latest.days_to_alarm)} days to the alarm level`;
}
