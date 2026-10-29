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
import { usePrefersReducedMotion } from "../lib/motion";
import { THEME_NAME } from "./theme";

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

/** A chart drawn into the returned element; it follows `options` and the element's size. */
export function useChart(options: echarts.EChartsCoreOption): RefObject<HTMLDivElement | null> {
  const element = useRef<HTMLDivElement>(null);
  const chart = useRef<echarts.ECharts | null>(null);

  useEffect(() => {
    const container = element.current;
    if (container === null) return;
    const instance = echarts.init(container, THEME_NAME);
    chart.current = instance;
    const observer = new ResizeObserver(() => instance.resize());
    observer.observe(container);
    return () => {
      observer.disconnect();
      instance.dispose();
      chart.current = null;
    };
  }, []);

  // The first drawing animates in (DESIGN.md section 13); later updates, such as the clock
  // moving on, redraw at once so the chart does not keep replaying. No animation for viewers
  // who ask for less motion.
  const reduced = usePrefersReducedMotion();
  const drawn = useRef(false);
  useEffect(() => {
    const instance = chart.current;
    if (instance === null) return;
    const animate = !drawn.current && !reduced;
    instance.setOption(
      { ...options, animation: animate, animationDuration: 600, animationEasing: "cubicOut" },
      { notMerge: true },
    );
    drawn.current = true;
  }, [options, reduced]);

  return element;
}
