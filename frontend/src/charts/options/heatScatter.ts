// The Furnace page's scatter: kWh per tonne against holding minutes for each heat, with the
// holding-time target and the best quarter of heats (DESIGN.md section 8.3).
import type { EChartsCoreOption } from "echarts/core";
import type { HeatDto } from "../../api/types";
import type { ChartColors } from "../theme";

const BEST_SHARE = 0.25;

/** The holding time the best quarter of heats stay within (nearest rank). */
export function bestQuartileMin(holdMinutes: number[]): number {
  if (holdMinutes.length === 0) throw new Error("There are no heats to rank.");
  const sorted = [...holdMinutes].sort((a, b) => a - b);
  return sorted[Math.max(0, Math.ceil(sorted.length * BEST_SHARE) - 1)];
}

export function heatScatterOptions(
  heats: HeatDto[],
  targetMin: number,
  bestQuartileMin: number,
  colors: ChartColors,
): EChartsCoreOption {
  return {
    animation: false,
    grid: { left: 56, right: 24, top: 32, bottom: 48 },
    tooltip: {
      trigger: "item",
      formatter: (point: { name: string; value: [number, number] }) =>
        `${point.name}: held ${point.value[0]} minutes, ${point.value[1]} kWh per tonne`,
    },
    xAxis: {
      type: "value",
      name: "Holding minutes",
      nameLocation: "middle",
      nameGap: 28,
      // Grid lines are horizontal only (DESIGN.md section 10).
      splitLine: { show: false },
    },
    yAxis: { type: "value", name: "kWh per tonne", scale: true },
    series: [
      {
        type: "scatter",
        symbolSize: 10,
        data: heats.map((heat) => {
          const above = heat.hold_min > targetMin;
          return {
            name: heat.id,
            value: [heat.hold_min, Math.round(heat.kwh_per_t)],
            itemStyle: {
              color: colors.molten,
              borderColor: above ? colors.brick : colors.forest,
              borderWidth: above ? 2 : 1,
            },
          };
        }),
        markLine: {
          silent: true,
          symbol: "none",
          label: { formatter: "{b}", position: "end" },
          data: [
            {
              name: `Target ${targetMin} min`,
              xAxis: targetMin,
              lineStyle: { color: colors.field, type: "dashed" },
              label: { color: colors.field },
            },
            {
              name: `Best quarter ${bestQuartileMin} min`,
              xAxis: bestQuartileMin,
              lineStyle: { color: colors.lichen, type: "dashed" },
              label: { color: colors.lichen },
            },
          ],
        },
      },
    ],
  };
}
