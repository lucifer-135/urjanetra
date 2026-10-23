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

/** The first and last dates of each run of days that are not counted. */
export function notCountedRuns(days: MvDayDto[]): [string, string][] {
  const runs: [string, string][] = [];
  days.forEach((day, at) => {
    if (day.counted) return;
    const previous = days[at - 1];
    if (previous !== undefined && !previous.counted) runs[runs.length - 1][1] = day.date;
    else runs.push([day.date, day.date]);
  });
  return runs;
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
    xAxis: {
      type: "category",
      data: dates,
      axisLabel: {
        formatter: (date: string) =>
          formatPlantDate(plantMidnight(date)).split(" ").slice(1).join(" "),
      },
    },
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
        markArea: {
          silent: true,
          data: notCountedRuns(days).map(([first, last]) => [
            {
              name: NOT_COUNTED,
              xAxis: first,
              itemStyle: { color: HATCH },
              label: { color: COLORS.lichen, position: "insideTop" },
            },
            { xAxis: last },
          ]),
        },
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
    ],
  };
}
