// A motor's vibration over the last 14 days with its warning and alarm levels (DESIGN.md 8.6).
import type { EChartsCoreOption } from "echarts/core";
import type { MachineSeriesDto } from "../../api/types";
import { formatPlantDate, formatPlantTime, plantIsoDate, plantMidnight } from "../../lib/format";
import type { ChartColors } from "../theme";

const DAY_SECONDS = 86_400;
// Every other midnight gets a tick, so two weeks of dates fit on a phone.
const TICK_EVERY_DAYS = 2;

export function vibrationTrendOptions(
  series: MachineSeriesDto,
  warn: number,
  alarm: number,
  colors: ChartColors,
): EChartsCoreOption {
  const first = series.ts.at(0);
  const last = series.ts.at(-1);
  const ticks: number[] = [];
  if (first !== undefined && last !== undefined) {
    for (
      let midnight = plantMidnight(plantIsoDate(first)) + DAY_SECONDS;
      midnight <= last;
      midnight += TICK_EVERY_DAYS * DAY_SECONDS
    ) {
      ticks.push(midnight * 1000);
    }
  }

  return {
    animation: false,
    grid: { left: 48, right: 16, top: 24, bottom: 32 },
    tooltip: {
      trigger: "axis",
      formatter: (points: { value: [number, number] }[]) => {
        const [point] = points;
        if (point === undefined) return "";
        const [ms, vib] = point.value;
        return `${vib.toFixed(1)} mm/s on ${formatPlantDate(ms / 1000)} at ${formatPlantTime(ms / 1000)}`;
      },
    },
    xAxis: {
      type: "time",
      axisLabel: {
        customValues: ticks,
        formatter: (value: number) =>
          formatPlantDate(value / 1000)
            .split(" ")
            .slice(1)
            .join(" "),
      },
    },
    yAxis: { type: "value", name: "mm/s", min: 0, max: Math.ceil(alarm + 1) },
    series: [
      {
        name: "Vibration",
        type: "line",
        symbol: "none",
        sampling: "lttb",
        color: colors.forest,
        lineStyle: { color: colors.forest, width: 2 },
        data: series.ts.map((ts, at) => [ts * 1000, series.vib_mm_s[at]]),
        markLine: {
          silent: true,
          symbol: "none",
          label: { formatter: "{b}", position: "insideEndTop" },
          data: [
            {
              name: `Warning ${warn} mm/s`,
              yAxis: warn,
              lineStyle: { color: colors.lichen, type: "dashed" },
              label: { color: colors.lichen },
            },
            {
              name: `Alarm ${alarm} mm/s`,
              yAxis: alarm,
              lineStyle: { color: colors.brick, type: "solid" },
              label: { color: colors.brick },
            },
          ],
        },
      },
    ],
  };
}
