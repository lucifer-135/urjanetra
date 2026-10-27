import { LineChart, ScatterChart } from "echarts/charts";
import {
  GridComponent,
  MarkAreaComponent,
  MarkLineComponent,
  TooltipComponent,
} from "echarts/components";
import * as echarts from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { useEffect, useRef, type RefObject } from "react";
import { useColorScheme } from "../lib/colorScheme";
import { CHART_COLORS, chartThemeName, type ChartColors } from "./theme";

// Only the parts of ECharts the dashboard draws, so the bundle stays small.
echarts.use([
  LineChart,
  ScatterChart,
  GridComponent,
  MarkAreaComponent,
  MarkLineComponent,
  TooltipComponent,
  CanvasRenderer,
]);

/** The chart colours for the viewer's colour scheme, for the option builders. */
export function useChartColors(): ChartColors {
  return CHART_COLORS[useColorScheme()];
}

/**
 * A chart drawn into the returned element; it follows `options`, the element's size and the
 * colour scheme. A theme cannot change on a live chart, so a new scheme draws a new chart.
 */
export function useChart(options: echarts.EChartsCoreOption): RefObject<HTMLDivElement | null> {
  const element = useRef<HTMLDivElement>(null);
  const chart = useRef<echarts.ECharts | null>(null);
  const scheme = useColorScheme();

  useEffect(() => {
    const container = element.current;
    if (container === null) return;
    const instance = echarts.init(container, chartThemeName(scheme));
    chart.current = instance;
    const observer = new ResizeObserver(() => instance.resize());
    observer.observe(container);
    return () => {
      observer.disconnect();
      instance.dispose();
      chart.current = null;
    };
  }, [scheme]);

  // After the chart above, so a chart drawn for a new scheme gets the options too.
  useEffect(() => {
    chart.current?.setOption(options, { notMerge: true });
  }, [options, scheme]);

  return element;
}
