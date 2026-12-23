// Verified savings by day: the adjusted baseline (dashed), actual energy (solid), the saving
// between them in Field tint, and the days that are not counted hatched (DESIGN.md 8.7 and 10).
import type { EChartsCoreOption } from "echarts/core";
import type { MvDayDto } from "../../api/types";
import { formatKwh, formatPlantDate, plantMidnight } from "../../lib/format";
import { COLORS } from "../theme";

const FIELD_TINT = "#e3efe6";
const NOT_COUNTED = "Not counted";
// Diagonal Lichen hatching for days whose savings are not counted: a small repeating SVG tile,
// which the canvas draws as a pattern.
const HATCH_TILE =
  "data:image/svg+xml;utf8," +
  encodeURIComponent(
    '<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8">' +
      '<path d="M-2,2 l4,-4 M0,8 l8,-8 M6,10 l4,-4" stroke="#5c6f66" stroke-opacity="0.5" ' +
      'stroke-width="1.5"/></svg>',
  );
const HATCH = { image: HATCH_TILE, repeat: "repeat" };

interface DayRun {
  /** Position of the first day in the run. */
  start: number;
  /** Position after the last day in the run. */
  end: number;
}

function notCountedRuns(days: MvDayDto[]): DayRun[] {
  const runs: DayRun[] = [];
  days.forEach((day, at) => {
    if (day.counted) return;
    const latest = runs.at(-1);
    if (latest?.end === at) latest.end = at + 1;
    else runs.push({ start: at, end: at + 1 });
  });
  return runs;
}

/** Where the label sits so that it grows towards the middle and the chart's edge cannot cut it. */
function labelPosition({ start, end }: DayRun, dayCount: number): string {
  const middle = (start + end) / 2 / dayCount;
  if (middle < 1 / 3) return "insideTopLeft";
  if (middle > 2 / 3) return "insideTopRight";
  return "insideTop";
}

/** The hatching over each run. One label names it: a label for each run would collide on a phone. */
function notCountedAreas(days: MvDayDto[]) {
  const runs = notCountedRuns(days);
  const longest = Math.max(...runs.map((run) => run.end - run.start));
  const labelled = runs.findLast((run) => run.end - run.start === longest);
  return runs.map((run) => [
    {
      name: NOT_COUNTED,
      xAxis: run.start,
      itemStyle: { color: HATCH },
      label: {
        show: run === labelled,
        color: COLORS.lichen,
        backgroundColor: COLORS.paper,
        padding: [2, 4],
        position: labelPosition(run, days.length),
      },
    },
    { xAxis: run.end },
  ]);
}

export function mvOptions(days: MvDayDto[]): EChartsCoreOption {
  const dates = days.map((day) => day.date);
  return {
    animation: false,
    grid: { left: 64, right: 16, top: 24, bottom: 32 },
    tooltip: {
      trigger: "axis",
      formatter: (points: { dataIndex: number }[]) => {
        const day = points.length > 0 ? days[points[0].dataIndex] : undefined;
        if (day === undefined) return "";
        const counted = day.counted ? "Counted" : NOT_COUNTED;
        return [
          formatPlantDate(plantMidnight(day.date)),
          `Adjusted baseline ${formatKwh(day.adjusted_baseline_kwh)}`,
          `Actual ${formatKwh(day.actual_kwh)}`,
          `Avoided ${formatKwh(day.avoided_kwh)} (${counted})`,
        ].join("<br/>");
      },
    },
    xAxis: [
      {
        type: "category",
        data: dates,
        axisLabel: {
          formatter: (date: string) =>
            formatPlantDate(plantMidnight(date)).split(" ").slice(1).join(" "),
        },
      },
      // The date axis can only place the hatching from the middle of one day to the middle of
      // another, which gives a single day no width. This hidden axis counts whole days.
      { type: "value", show: false, min: 0, max: days.length, axisPointer: { show: false } },
    ],
    yAxis: { type: "value", name: "kWh per day" },
    series: [
      {
        name: "Actual",
        type: "line",
        stack: "saving",
        symbol: "none",
        color: COLORS.forest,
        lineStyle: { color: COLORS.forest, width: 2, type: "solid" },
        data: days.map((day) => day.actual_kwh),
      },
      {
        // Stacked on the actual line, so its area fills up to the baseline: the saving.
        name: "Saving",
        type: "line",
        stack: "saving",
        symbol: "none",
        lineStyle: { width: 0 },
        areaStyle: { color: FIELD_TINT, opacity: 1 },
        data: days.map((day) => Math.max(0, day.adjusted_baseline_kwh - day.actual_kwh)),
      },
      {
        name: "Adjusted baseline",
        type: "line",
        symbol: "none",
        color: COLORS.lichen,
        lineStyle: { color: COLORS.lichen, width: 2, type: "dashed" },
        data: days.map((day) => day.adjusted_baseline_kwh),
      },
      {
        name: NOT_COUNTED,
        type: "line",
        xAxisIndex: 1,
        data: [],
        markArea: { silent: true, data: notCountedAreas(days) },
      },
    ],
  };
}
