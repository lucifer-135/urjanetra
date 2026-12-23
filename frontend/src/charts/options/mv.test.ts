import { describe, expect, it } from "vitest";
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
  xAxisIndex?: number;
  lineStyle?: { type?: string; color?: string };
  markArea?: {
    data: [
      {
        xAxis: number;
        name: string;
        itemStyle: { color: { image?: string } };
        label: { show: boolean; position: string; backgroundColor: string };
      },
      { xAxis: number },
    ][];
  };
};

/** A story of `length` days in which only the days in `notCounted` are not counted. */
function story(length: number, notCounted: number[]) {
  return Array.from({ length }, (_, at) => ({
    ...MV_DAY,
    date: new Date(Date.UTC(2026, 1, 2 + at)).toISOString().slice(0, 10),
    counted: !notCounted.includes(at),
  }));
}

function areasOf(options: ReturnType<typeof mvOptions>) {
  return (options.series as Series[]).flatMap((s) => s.markArea?.data ?? []);
}

describe("mvOptions", () => {
  const options = mvOptions(DAYS);
  const series = options.series as Series[];

  it("draws the adjusted baseline dashed and the actual energy solid", () => {
    const baseline = series.find((s) => s.name === "Adjusted baseline");
    const actual = series.find((s) => s.name === "Actual");

    expect(baseline?.lineStyle?.type).toBe("dashed");
    expect(actual?.lineStyle?.type ?? "solid").toBe("solid");
  });

  it("hatches each run of days that are not counted over its whole days", () => {
    const areas = areasOf(options);
    const hatched = series.find((s) => s.markArea !== undefined);
    const dayAxis = (options.xAxis as object[])[hatched?.xAxisIndex ?? 0];

    expect(dayAxis).toMatchObject({ type: "value", show: false, min: 0, max: DAYS.length });
    expect(areas.map(([start, end]) => [start.xAxis, end.xAxis])).toEqual([
      [1, 3],
      [4, 5],
    ]);
    expect(areas.every(([start]) => start.name === "Not counted")).toBe(true);
    expect(
      areas.every(([start]) => start.itemStyle.color.image?.startsWith("data:image/svg+xml")),
    ).toBe(true);
  });

  it("labels only the longest run, so that labels cannot collide on a phone", () => {
    const shown = areasOf(options).map(([start]) => start.label.show);

    expect(shown).toEqual([true, false]);
  });

  it("gives the label a plain background, so the hatching does not run through its text", () => {
    const [[start]] = areasOf(options);

    expect(start.label.backgroundColor).toBe("#ffffff");
  });

  it.each([
    ["the first days", [0], "insideTopLeft"],
    ["the middle", [29, 30], "insideTop"],
    ["the last day", [60], "insideTopRight"],
  ])("keeps the label of a run at %s inside the chart", (_, notCounted, position) => {
    const [[start]] = areasOf(mvOptions(story(61, notCounted)));

    expect(start.label).toMatchObject({ show: true, position });
  });
});
