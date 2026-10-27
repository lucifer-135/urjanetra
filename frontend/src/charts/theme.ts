// The shared ECharts look (DESIGN.md section 10). Canvas charts cannot read CSS variables, so
// the colours repeat the values in styles/tokens.css, once for each colour scheme.
import * as echarts from "echarts/core";
import type { ColorScheme } from "../lib/colorScheme";

export type ChartColors = {
  forest: string;
  field: string;
  fieldTint: string;
  molten: string;
  brick: string;
  lichen: string;
  rule: string;
  paper: string;
  sunBand: string;
  peakBand: string;
  series: {
    furnace: string;
    air: string;
    sand_fettling: string;
    pumps: string;
    lighting_misc: string;
  };
};

export const CHART_COLORS: Record<ColorScheme, ChartColors> = {
  light: {
    forest: "#0f3b2c",
    field: "#156038",
    fieldTint: "#e3efe6",
    molten: "#f0a830",
    brick: "#a8321e",
    lichen: "#5c6f66",
    rule: "#d9e0db",
    paper: "#ffffff",
    sunBand: "#f6e3a6",
    peakBand: "#a8321e24",
    series: {
      furnace: "#f0a830",
      air: "#56b4e9",
      sand_fettling: "#cc79a7",
      pumps: "#0072b2",
      lighting_misc: "#8c9a93",
    },
  },
  dark: {
    forest: "#e3ece6",
    field: "#5cc489",
    fieldTint: "#1d3528",
    molten: "#f2b24a",
    brick: "#f2866f",
    lichen: "#9db0a6",
    rule: "#2e3e36",
    paper: "#16221c",
    sunBand: "#4a3f1c",
    peakBand: "#f2866f2e",
    series: {
      furnace: "#f0a830",
      air: "#56b4e9",
      sand_fettling: "#cc79a7",
      pumps: "#3a9bdc",
      lighting_misc: "#8c9a93",
    },
  },
};

export type SeriesGroup = keyof ChartColors["series"];

export function chartThemeName(scheme: ColorScheme): string {
  return `urjanetra-${scheme}`;
}

const FONT = '"DM Sans Variable", "DM Sans", sans-serif';

for (const scheme of ["light", "dark"] as const) {
  const colors = CHART_COLORS[scheme];
  const axis = {
    axisLine: { show: false },
    axisTick: { show: false },
    axisLabel: { color: colors.lichen, fontFamily: FONT, fontSize: 12 },
    nameTextStyle: { color: colors.lichen, fontFamily: FONT, fontSize: 12 },
    splitLine: { show: false },
  };
  echarts.registerTheme(chartThemeName(scheme), {
    color: Object.values(colors.series),
    backgroundColor: "transparent",
    textStyle: { fontFamily: FONT, fontSize: 12, color: colors.lichen },
    // Grid lines are horizontal only, so only the value axis draws them.
    valueAxis: { ...axis, splitLine: { show: true, lineStyle: { color: colors.rule } } },
    timeAxis: axis,
    categoryAxis: axis,
    // The tooltip is the inverse of the panel, as in the CSS tooltips.
    tooltip: {
      backgroundColor: colors.forest,
      borderWidth: 0,
      textStyle: { color: colors.paper, fontFamily: FONT, fontSize: 12 },
    },
  });
}
