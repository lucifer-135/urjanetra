// The Furnace page's scatter: kWh per tonne against holding minutes for each heat, with the
// holding-time target and the best quarter of heats (DESIGN.md section 8.3).
import type { EChartsCoreOption } from "echarts/core";
import type { HeatDto } from "../../api/types";
import { COLORS } from "../theme";

const BEST_SHARE = 0.25;

/** The holding time the best quarter of heats stay within (nearest rank). */
export function bestQuartileMin(holdMinutes: number[]): number {
  if (holdMinutes.length === 0) throw new Error("There are no heats to rank.");
  const sorted = [...holdMinutes].sort((a, b) => a - b);
  return sorted[Math.max(0, Math.ceil(sorted.length * BEST_SHARE) - 1)];
}

// One row of 12 px label text.
const LABEL_ROW_PX = 16;

export function heatScatterOptions(
  heats: HeatDto[],
  targetMin: number,
  bestQuartileMin: number,
): EChartsCoreOption {
  // The two lines are often a few minutes apart, so labels centred on them overlap, and on a
  // phone a label can run off the edge. Both labels run from their line towards the side with
  // more room: right when the lines are in the left half of the axis, left otherwise. The label
  // that passes over the other line sits a row higher.
  const longestMin = Math.max(targetMin, bestQuartileMin, ...heats.map((heat) => heat.hold_min));
  const runLeft = (targetMin + bestQuartileMin) / 2 > longestMin / 2;
  const bestIsLeft = bestQuartileMin <= targetMin;
  const lineLabel = (isLeftLine: boolean) => ({
    align: runLeft ? "right" : "left",
    padding: runLeft ? [0, 4, 0, 0] : [0, 0, 0, 4],
    offset: [0, isLeftLine !== runLeft ? -LABEL_ROW_PX : 0],
  });
  return {
    animation: false,
    // Room above the plot for two rows of line labels and the axis name above them.
    grid: { left: 56, right: 24, top: 32 + 2 * LABEL_ROW_PX, bottom: 48 },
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
    yAxis: { type: "value", name: "kWh per tonne", nameGap: 15 + 2 * LABEL_ROW_PX, scale: true },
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
              color: COLORS.molten,
              borderColor: above ? COLORS.brick : COLORS.forest,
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
              lineStyle: { color: COLORS.field, type: "dashed" },
              label: {
                color: COLORS.field,
                ...lineLabel(!bestIsLeft),
              },
            },
            {
              name: `Best quarter ${bestQuartileMin} min`,
              xAxis: bestQuartileMin,
              lineStyle: { color: COLORS.lichen, type: "dashed" },
              label: { color: COLORS.lichen, ...lineLabel(bestIsLeft) },
            },
          ],
        },
      },
    ],
  };
}
