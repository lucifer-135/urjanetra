// Which day a melting plan is for (backend runtime/pipeline.py: plans are made at 18:00).
import type { SimStatusDto } from "../api/types";
import { plantMidnight } from "./format";

const DAY_MS = 86_400_000;
const PLANNING_SECONDS = 18 * 3600;

/** Sunday is the plant's weekly off. */
export function isWorkingDate(isoDate: string): boolean {
  return new Date(`${isoDate}T00:00:00Z`).getUTCDay() !== 0;
}

export function nextWorkingDate(isoDate: string): string {
  let next = new Date(`${isoDate}T00:00:00Z`).getTime() + DAY_MS;
  while (!isWorkingDate(new Date(next).toISOString().slice(0, 10))) next += DAY_MS;
  return new Date(next).toISOString().slice(0, 10);
}

export function previousWorkingDate(isoDate: string): string {
  let previous = new Date(`${isoDate}T00:00:00Z`).getTime() - DAY_MS;
  while (!isWorkingDate(new Date(previous).toISOString().slice(0, 10))) previous -= DAY_MS;
  return new Date(previous).toISOString().slice(0, 10);
}

/** Tomorrow's plan once it has been made (18:00), otherwise the plan for today. */
export function defaultPlanDate(sim: SimStatusDto): string {
  const planned = sim.now_ts - plantMidnight(sim.date) >= PLANNING_SECONDS;
  return planned || !isWorkingDate(sim.date) ? nextWorkingDate(sim.date) : sim.date;
}
