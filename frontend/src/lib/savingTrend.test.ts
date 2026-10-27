import { describe, expect, it } from "vitest";
import type { MvDayDto } from "../api/types";
import { MV_DAY } from "../test/fixtures";
import { savingTrend, savingTrendSentence } from "./savingTrend";

/** A verified day on 1 March plus `offset` days, saving `inr` in total. */
function day(offset: number, inr: number, counted = true): MvDayDto {
  const date = new Date(Date.UTC(2026, 2, 1 + offset)).toISOString().slice(0, 10);
  return { ...MV_DAY, date, energy_saving_inr: inr, tod_saving_inr: 0, counted };
}

describe("savingTrend", () => {
  it("compares the last seven verified days with the seven before, in date order", () => {
    const days = [
      ...Array.from({ length: 7 }, (_, i) => day(i + 7, 1200)),
      ...Array.from({ length: 7 }, (_, i) => day(i, 1000)),
    ];
    const trend = savingTrend(days);
    expect(trend.points).toEqual([1200, 1200, 1200, 1200, 1200, 1200, 1200]);
    expect(trend.dayCount).toBe(7);
    expect(trend.lastWeekInr).toBe(8400);
    expect(trend.weekBeforeInr).toBe(7000);
    expect(trend.changePct).toBeCloseTo(20);
  });

  it("leaves a gap for a day that is not counted and adds only counted days", () => {
    const trend = savingTrend([day(0, 1000), day(1, 900, false), day(2, 1100)]);
    expect(trend.points).toEqual([1000, null, 1100]);
    expect(trend.dayCount).toBe(3);
    expect(trend.lastWeekInr).toBe(2100);
    expect(trend.weekBeforeInr).toBeNull();
    expect(trend.changePct).toBeNull();
  });

  it("has nothing to show before any day is verified", () => {
    expect(savingTrend([]).points).toEqual([]);
  });
});

describe("savingTrendSentence", () => {
  it("states the week's saving and the change on the week before", () => {
    expect(
      savingTrendSentence({
        points: [],
        dayCount: 7,
        lastWeekInr: 8400,
        weekBeforeInr: 7000,
        changePct: 20,
      }),
    ).toBe("₹8,400 in the last 7 verified days, 20% more than the 7 days before.");
    expect(
      savingTrendSentence({
        points: [],
        dayCount: 7,
        lastWeekInr: 7000,
        weekBeforeInr: 8400,
        changePct: -16.7,
      }),
    ).toBe("₹7,000 in the last 7 verified days, 17% less than the 7 days before.");
  });

  it("leaves out the comparison when there is no earlier week", () => {
    expect(
      savingTrendSentence({
        points: [],
        dayCount: 3,
        lastWeekInr: 2100,
        weekBeforeInr: null,
        changePct: null,
      }),
    ).toBe("₹2,100 in the last 3 verified days.");
  });

  it("names a single day as one day", () => {
    expect(
      savingTrendSentence({
        points: [],
        dayCount: 1,
        lastWeekInr: 900,
        weekBeforeInr: null,
        changePct: null,
      }),
    ).toBe("₹900 on the last verified day.");
  });
});
