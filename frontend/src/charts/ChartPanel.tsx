import type { EChartsCoreOption } from "echarts/core";
import { useState, type ReactNode } from "react";
import { Button } from "../components/Button";
import { useChart } from "./useChart";

type ChartPanelProps = {
  title: string;
  /** One sentence that says what the chart shows, for screen readers and the table view. */
  summary: string;
  options: EChartsCoreOption;
  /** The chart's data as a table, shown instead of the chart on request. */
  table: ReactNode;
  /** Controls above the chart, such as its legend. */
  controls?: ReactNode;
  /** Inside another panel the chart has no border of its own, and its title is one level down. */
  nested?: boolean;
};

/**
 * A chart with its title outside the canvas and a switch between the chart and its table
 * (DESIGN.md section 10). The switch names the view it shows next, so it is not also a pressed
 * toggle: screen readers would then read "Show as chart, pressed".
 */
export function ChartPanel({
  title,
  summary,
  options,
  table,
  controls,
  nested = false,
}: ChartPanelProps) {
  const [asTable, setAsTable] = useState(false);
  const Title = nested ? "h3" : "h2";
  return (
    <section
      className={nested ? "" : "rounded-panel border border-rule bg-paper p-4 shadow-card md:p-6"}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Title className={nested ? "font-medium" : "font-display text-lg leading-6 font-semibold"}>
          {title}
        </Title>
        <Button onClick={() => setAsTable((shown) => !shown)} className="px-3 text-sm">
          {asTable ? "Show as chart" : "Show as table"}
        </Button>
      </div>
      <p className="mt-1 max-w-[72ch] text-sm text-lichen">{summary}</p>
      {controls}
      {asTable ? (
        <div className="mt-4 max-h-96 overflow-auto">{table}</div>
      ) : (
        <Chart options={options} summary={summary} />
      )}
    </section>
  );
}

function Chart({ options, summary }: { options: EChartsCoreOption; summary: string }) {
  const element = useChart(options);
  return <div ref={element} role="img" aria-label={summary} className="mt-4 h-80 w-full" />;
}
