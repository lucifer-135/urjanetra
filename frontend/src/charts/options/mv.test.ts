import { describe, expect, it } from "vitest";
import { CHART_COLORS } from "../theme";
import { MV_DAY } from "../../test/fixtures";
import { mvOptions } from "./mv";

const DAYS = [
  { ...MV_DAY, date: "2026-03-23", counted: true },
  { ...MV_DAY, date: "2026-03-24", counted: false, state: "checking" as const },
  { ...MV_DAY, date: "2026-03-25", counted: false, state: "drifts" as const },
  { ...MV_DAY, date: "2026-03-26", counted: true },
  { ...MV_DAY, date: "2026-03-27", counted: false, state: "checking" as const },
];

type Series = {
  name: string;
  lineStyle?: { type?: string; color?: string };
  markArea?: {
    data: [
      { xAxis: string; name: string; itemStyle: { color: { image?: string } } },
      { xAxis: string },
    ][];
  };
};

describe("mvOptions", () => {
  const options = mvOptions(DAYS, CHART_COLORS.light);
  const series = options.series as Series[];

  it("draws the adjusted baseline dashed and the actual energy solid", () => {
    const baseline = series.find((s) => s.name === "Adjusted baseline");
    const actual = series.find((s) => s.name === "Actual");

    expect(baseline?.lineStyle?.type).toBe("dashed");
    expect(actual?.lineStyle?.type ?? "solid").toBe("solid");
  });

  it("hatches each run of days that are not counted and labels it", () => {
    const areas = series.flatMap((s) => s.markArea?.data ?? []);

    expect(areas.map(([start, end]) => [start.xAxis, end.xAxis])).toEqual([
      ["2026-03-24", "2026-03-25"],
      ["2026-03-27", "2026-03-27"],
    ]);
    expect(areas.every(([start]) => start.name === "Not counted")).toBe(true);
    expect(
      areas.every(([start]) => start.itemStyle.color.image?.startsWith("data:image/svg+xml")),
    ).toBe(true);
  });
});
