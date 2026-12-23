// The shared ECharts look (DESIGN.md section 10). Canvas charts cannot read CSS variables, so
// the colours repeat the values in styles/tokens.css.
import * as echarts from "echarts/core";

export const COLORS = {
  forest: "#0f3b2c",
  field: "#156038",
  molten: "#f0a830",
  brick: "#a8321e",
  lichen: "#5c6f66",
  rule: "#d9e0db",
  paper: "#ffffff",
  sunBand: "#f6e3a6",
  peakBand: "#a8321e24",
} as const;

export const SERIES_COLORS = {
  furnace: "#f0a830",
  air: "#56b4e9",
  sand_fettling: "#cc79a7",
  pumps: "#0072b2",
  lighting_misc: "#8c9a93",
} as const;

export const THEME_NAME = "urjanetra";

const FONT = '"DM Sans Variable", "DM Sans", sans-serif';
const axis = {
  axisLine: { show: false },
  axisTick: { show: false },
  axisLabel: { color: COLORS.lichen, fontFamily: FONT, fontSize: 12 },
  nameTextStyle: { color: COLORS.lichen, fontFamily: FONT, fontSize: 12 },
  splitLine: { show: false },
};

echarts.registerTheme(THEME_NAME, {
  color: Object.values(SERIES_COLORS),
  backgroundColor: "transparent",
  textStyle: { fontFamily: FONT, fontSize: 12, color: COLORS.lichen },
  // Grid lines are horizontal only, so only the value axis draws them.
  valueAxis: { ...axis, splitLine: { show: true, lineStyle: { color: COLORS.rule } } },
  timeAxis: axis,
  categoryAxis: axis,
  // Pointing at a chart highlights every line at once, which says nothing and lightens the
  // colours until they no longer match the legend. The pointer line and the tooltip are enough.
  line: { emphasis: { disabled: true } },
  tooltip: {
    backgroundColor: COLORS.forest,
    borderWidth: 0,
    textStyle: { color: COLORS.paper, fontFamily: FONT, fontSize: 12 },
  },
});
