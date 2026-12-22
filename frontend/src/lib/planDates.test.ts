import { describe, expect, it } from "vitest";
import { SIM_LIVE_DAY_31_EVENING } from "../test/fixtures";
import { defaultPlanDate, nextWorkingDate, previousWorkingDate } from "./planDates";

describe("working dates", () => {
  it("steps over Sunday, the weekly off, in both directions", () => {
    // 7 February 2026 is a Saturday and 9 February a Monday.
    expect(nextWorkingDate("2026-02-07")).toBe("2026-02-09");
    expect(previousWorkingDate("2026-02-09")).toBe("2026-02-07");
    expect(nextWorkingDate("2026-02-04")).toBe("2026-02-05");
  });
});

describe("defaultPlanDate", () => {
  it("moves on to the next working day when its plan is made at 18:00", () => {
    const evening = SIM_LIVE_DAY_31_EVENING;
    expect(defaultPlanDate(evening)).toBe("2026-02-05");
    expect(defaultPlanDate({ ...evening, now_ts: evening.now_ts - 2 * 3600 })).toBe("2026-02-04");
  });
});
