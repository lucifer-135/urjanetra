import { ApiError, apiGet } from "./client";
import type { SchedulePlanDto } from "./types";

/** The melting plan for a day as known at `asOf`, or null when none was made for it. */
export async function planFor(date: string, asOf: number): Promise<SchedulePlanDto | null> {
  try {
    return await apiGet("/api/schedule/{plan_date}", {
      path: { plan_date: date },
      query: { as_of: asOf },
    });
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}
