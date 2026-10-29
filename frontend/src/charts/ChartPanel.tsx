import type { EChartsCoreOption } from "echarts/core";
import { useState, type ReactNode } from "react";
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
};

/**
 * A chart with its title outside the canvas and a switch between the chart and its table
 * (DESIGN.md section 10). The switch names the view it shows next, so it is not also a pressed
 * toggle: screen readers would then read "Show as chart, pressed".
 */
export function ChartPanel({ title, summary, options, table, controls }: ChartPanelProps) {
  const [asTable, setAsTable] = useState(false);
  return (
    <section className="rounded-panel border border-rule bg-paper p-4 md:p-6 shadow-card">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-medium">{title}</h2>
        <button
          type="button"
          onClick={() => setAsTable((shown) => !shown)}
          className="min-h-11 rounded-control border border-rule bg-paper px-3 py-1 text-sm font-medium text-forest not-disabled:hover:border-lichen not-disabled:hover:bg-mist"
        >
          {asTable ? "Show as chart" : "Show as table"}
        </button>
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
