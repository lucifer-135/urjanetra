import type { MvDayDto } from "../api/types";
import { formatInr } from "./format";

const WEEK_DAYS = 7;

export type SavingTrend = {
  /** The saving of each of the last verified days, oldest first; null for a day not counted. */
  points: (number | null)[];
  /** How many verified days the points cover: up to seven. */
  dayCount: number;
  lastWeekInr: number;
  /** The seven verified days before them; null until there are seven. */
  weekBeforeInr: number | null;
  changePct: number | null;
};

function daySaving(day: MvDayDto): number {
  return day.energy_saving_inr + day.tod_saving_inr;
}

function countedTotal(days: MvDayDto[]): number {
  return days.filter((day) => day.counted).reduce((total, day) => total + daySaving(day), 0);
}

/** The verified saving of the last seven verified days, and how it compares with the seven before. */
export function savingTrend(days: MvDayDto[]): SavingTrend {
  const sorted = [...days].sort((a, b) => a.date.localeCompare(b.date));
  const lastWeek = sorted.slice(-WEEK_DAYS);
  const weekBefore = sorted.slice(-2 * WEEK_DAYS, -WEEK_DAYS);
  const lastWeekInr = countedTotal(lastWeek);
  // Only a full earlier week is compared, so a short first week does not make a large change.
  const weekBeforeInr = weekBefore.length === WEEK_DAYS ? countedTotal(weekBefore) : null;
  return {
    points: lastWeek.map((day) => (day.counted ? daySaving(day) : null)),
    dayCount: lastWeek.length,
    lastWeekInr,
    weekBeforeInr,
    changePct:
      weekBeforeInr !== null && weekBeforeInr > 0
        ? ((lastWeekInr - weekBeforeInr) / weekBeforeInr) * 100
        : null,
  };
}

export function savingTrendSentence(trend: SavingTrend): string {
  const week =
    trend.dayCount === 1
      ? `${formatInr(trend.lastWeekInr)} on the last verified day`
      : `${formatInr(trend.lastWeekInr)} in the last ${trend.dayCount} verified days`;
  if (trend.changePct === null) return `${week}.`;
  const size = Math.round(Math.abs(trend.changePct));
  if (size === 0) return `${week}, the same as the ${WEEK_DAYS} days before.`;
  const direction = trend.changePct > 0 ? "more" : "less";
  return `${week}, ${size}% ${direction} than the ${WEEK_DAYS} days before.`;
}
