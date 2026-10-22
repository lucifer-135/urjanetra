import { describe, expect, it } from "vitest";
import { MV_DAY, SIM_DAY_66, WEEK_KPIS } from "../test/fixtures";
import { summarySentence, weekSummary, type WeekSummary } from "./summary";

const IMPROVING: WeekSummary = {
  phase: "improving",
  day: 66,
  learningDays: 28,
  sec: 836,
  baselineSec: 927,
  guardrail: { state: "holds", rejectsHigh: false, outputLow: false },
};

describe("summarySentence", () => {
  it("compares this week with the adjusted baseline when the guardrails hold", () => {
    expect(summarySentence(IMPROVING)).toBe(
      "This week the plant used 836 kWh per tonne of liquid metal, 9.8% below its adjusted " +
        "baseline. Output and rejects held.",
    );
  });

  it("says the savings are not counted while rejects drift", () => {
    const drifting = {
      ...IMPROVING,
      guardrail: { state: "drifts", rejectsHigh: true, outputLow: false },
    } as const;

    expect(summarySentence(drifting)).toMatch(
      / Rejects rose above the usual level, so this week's savings are not counted yet\.$/,
    );
  });

  it("explains the learning phase", () => {
    expect(summarySentence({ ...IMPROVING, phase: "learning", day: 12 })).toBe(
      "UrjaNetra is learning this plant's normal pattern (day 12 of 28). " +
        "Recommendations start in week 5.",
    );
  });

  it("waits for a verified day before comparing", () => {
    expect(summarySentence({ ...IMPROVING, baselineSec: null })).toBe(
      "This week the plant has used 836 kWh per tonne of liquid metal so far. The comparison " +
        "with its adjusted baseline starts when the first day of the week is verified.",
    );
  });

  it("says when a recent change is still being checked", () => {
    const checking = {
      ...IMPROVING,
      guardrail: { state: "checking", rejectsHigh: false, outputLow: false },
    } as const;

    expect(summarySentence(checking)).toMatch(
      / Output and rejects are being checked after a recent change\.$/,
    );
  });
});

describe("weekSummary", () => {
  it("scales this week's SEC by its verified days' baseline and actual energy", () => {
    const days = [
      { ...MV_DAY, date: "2026-03-08", adjusted_baseline_kwh: 9000, actual_kwh: 8500 },
      { ...MV_DAY, date: "2026-03-09", adjusted_baseline_kwh: 10_000, actual_kwh: 9000 },
      { ...MV_DAY, date: "2026-03-10", adjusted_baseline_kwh: 10_000, actual_kwh: 9000 },
    ];

    const summary = weekSummary(SIM_DAY_66, WEEK_KPIS, days);

    // The week started on Monday 9 March; Sunday 8 March belongs to the week before.
    expect(summary.baselineSec).toBeCloseTo(836 * (20_000 / 18_000));
    expect(summary.sec).toBe(836);
    expect(summary.guardrail).toEqual({ state: "holds", rejectsHigh: false, outputLow: false });
  });

  it("takes the guardrail from the latest working day", () => {
    const days = [
      { ...MV_DAY, date: "2026-03-07", state: "drifts" as const, reject_rate: 0.056 },
      { ...MV_DAY, date: "2026-03-08", state: "not_applicable" as const },
    ];

    expect(weekSummary(SIM_DAY_66, WEEK_KPIS, days).guardrail).toEqual({
      state: "drifts",
      rejectsHigh: true,
      outputLow: false,
    });
  });
});
