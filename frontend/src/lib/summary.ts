// The Overview's summary sentence: this week's energy per tonne against the adjusted baseline,
// with what the guardrails say about output and rejects (DESIGN.md section 8.1).
import type { KpiSummaryDto, MvDayDto, SimStatusDto } from "../api/types";
import { formatPct, plantIsoDate } from "./format";

// The simulator's learning phase, days 1-28 (backend domain/time.py LEARNING_DAYS).
const LEARNING_DAYS = 28;
// The guardrail limits (ARCHITECTURE.md section 6.12): rejects at most 1 point above the
// learning phase, output at least 98% of plan.
const REJECT_MARGIN = 0.01;
const MIN_OUTPUT_RATIO = 0.98;

export type GuardrailSummary = {
  state: "checking" | "holds" | "drifts";
  rejectsHigh: boolean;
  outputLow: boolean;
};

export type WeekSummary = {
  phase: SimStatusDto["phase"];
  day: number;
  learningDays: number;
  /** This week's plant SEC so far, in kWh per tonne of liquid metal. */
  sec: number | null;
  /** The adjusted baseline's SEC for the same week, once a day of it is verified. */
  baselineSec: number | null;
  /** The latest working day's guardrail. */
  guardrail: GuardrailSummary | null;
};

/**
 * This week's SEC comes from the KPI summary. Its baseline is the same SEC scaled by the week's
 * verified days: adjusted baseline energy over actual energy, as both cover the same tonnes.
 */
export function weekSummary(
  sim: SimStatusDto,
  kpis: KpiSummaryDto,
  mvDays: MvDayDto[],
): WeekSummary {
  const weekStart = plantIsoDate(kpis.from_ts);
  const days = [...mvDays].sort((a, b) => a.date.localeCompare(b.date));
  const week = days.filter((day) => day.date >= weekStart);
  const actual = week.reduce((total, day) => total + day.actual_kwh, 0);
  const baseline = week.reduce((total, day) => total + day.adjusted_baseline_kwh, 0);
  const sec = kpis.sec_plant;
  const latest = days.reverse().find((day) => day.state !== "not_applicable");
  return {
    phase: sim.phase,
    day: sim.day,
    learningDays: LEARNING_DAYS,
    sec,
    baselineSec: sec !== null && actual > 0 ? (sec * baseline) / actual : null,
    guardrail:
      latest === undefined || latest.state === "not_applicable"
        ? null
        : {
            state: latest.state,
            rejectsHigh: latest.reject_rate > latest.reject_reference + REJECT_MARGIN,
            outputLow: latest.output_ratio < MIN_OUTPUT_RATIO,
          },
  };
}

/** One or two sentences in plain words; they always cover output and rejects with savings. */
export function summarySentence(summary: WeekSummary): string {
  if (summary.phase === "learning") {
    return (
      `UrjaNetra is learning this plant's normal pattern (day ${summary.day} of ` +
      `${summary.learningDays}). Recommendations start in week 5.`
    );
  }
  if (summary.sec === null) return "This week the plant has not produced any liquid metal yet.";

  const sec = Math.round(summary.sec);
  if (summary.baselineSec === null) {
    return (
      `This week the plant has used ${sec} kWh per tonne of liquid metal so far. The ` +
      "comparison with its adjusted baseline starts when the first day of the week is verified."
    );
  }
  const change = 1 - summary.sec / summary.baselineSec;
  const comparison =
    change >= 0
      ? `${formatPct(change)} below its adjusted baseline`
      : `${formatPct(-change)} above its adjusted baseline`;
  return `This week the plant used ${sec} kWh per tonne of liquid metal, ${comparison}. ${guardrailSentence(summary.guardrail)}`;
}

function guardrailSentence(guardrail: GuardrailSummary | null): string {
  if (guardrail === null || guardrail.state === "holds") return "Output and rejects held.";
  if (guardrail.state === "checking") {
    return "Output and rejects are being checked after a recent change.";
  }
  if (guardrail.rejectsHigh) {
    return "Rejects rose above the usual level, so this week's savings are not counted yet.";
  }
  if (guardrail.outputLow) {
    return "Output fell below the plan, so this week's savings are not counted yet.";
  }
  return "The guardrails found a problem, so this week's savings are not counted yet.";
}
