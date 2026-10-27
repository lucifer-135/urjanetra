// Verified savings by day: the adjusted baseline (dashed), actual energy (solid), the saving
// between them in Field tint, and the days that are not counted hatched (DESIGN.md 8.7 and 10).
import type { EChartsCoreOption } from "echarts/core";
import type { MvDayDto } from "../../api/types";
import { formatKwh, formatPlantDate, plantMidnight } from "../../lib/format";
import type { ChartColors } from "../theme";

const NOT_COUNTED = "Not counted";
// Diagonal Lichen hatching for days whose savings are not counted: a small repeating SVG tile,
// which the canvas draws as a pattern.
function hatchPattern(stroke: string) {
  const tile =
    "data:image/svg+xml;utf8," +
    encodeURIComponent(
      '<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8">' +
        `<path d="M-2,2 l4,-4 M0,8 l8,-8 M6,10 l4,-4" stroke="${stroke}" stroke-opacity="0.5" ` +
        'stroke-width="1.5"/></svg>',
    );
  return { image: tile, repeat: "repeat" };
}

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

export function mvOptions(days: MvDayDto[], colors: ChartColors): EChartsCoreOption {
  const hatch = hatchPattern(colors.lichen);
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
        color: colors.forest,
        lineStyle: { color: colors.forest, width: 2, type: "solid" },
        data: days.map((day) => day.actual_kwh),
        markArea: {
          silent: true,
          data: notCountedRuns(days).map(([first, last]) => [
            {
              name: NOT_COUNTED,
              xAxis: first,
              itemStyle: { color: hatch },
              label: { color: colors.lichen, position: "insideTop" },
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
        areaStyle: { color: colors.fieldTint, opacity: 1 },
        data: days.map((day) => Math.max(0, day.adjusted_baseline_kwh - day.actual_kwh)),
      },
      {
        name: "Adjusted baseline",
        type: "line",
        symbol: "none",
        color: colors.lichen,
        lineStyle: { color: colors.lichen, width: 2, type: "dashed" },
        data: days.map((day) => day.adjusted_baseline_kwh),
      },
    ],
  };
}
