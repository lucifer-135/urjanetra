import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { ApiError, apiGet, SERVER_UNREACHABLE } from "../api/client";
import { clockQuery, usePlant, useSim } from "../api/queries";
import type { EnergySeriesResponseDto, PlantDto, SimStatusDto } from "../api/types";
import { ChartPanel } from "../charts/ChartPanel";
import {
  groupLoads,
  groupTotals,
  LOAD_GROUPS,
  loadStackOptions,
  loadTable,
  peakDemandKw,
  type GroupTotal,
  type LoadGroup,
  type LoadSeries,
} from "../charts/options/loadStack";
import { SERIES_COLORS } from "../charts/theme";
import { PowerFactorDemand } from "../components/PowerFactorDemand";
import { RangePicker, type DateRange } from "../components/RangePicker";
import { TodayStrip } from "../components/TodayStrip";
import { tariffSegments } from "../lib/dayStrip";
import { formatInr, formatKwh, formatPct, formatPlantDate, plantMidnight } from "../lib/format";
import { PanelSkeleton } from "../components/Skeleton";

const DAY_SECONDS = 86_400;
// The story's first day (domain/time.py SIM_DAY_1).
const FIRST_DATE = "2026-01-05";

/** Where the energy went: the day strip, power by load group, a table of the groups, and the
 * incomer's power factor and maximum demand. */
export function EnergyPage() {
  const simQuery = useSim();
  const plantQuery = usePlant();
  const sim = simQuery.data;
  const plant = plantQuery.data;
  const [chosen, setChosen] = useState<DateRange | null>(null);
  const range = chosen ?? (sim === undefined ? null : { date: sim.date, span: "day" as const });

  const fromTs =
    range === null ? 0 : plantMidnight(range.date) - (range.span === "week" ? 6 * DAY_SECONDS : 0);
  const toTs = range === null ? 0 : plantMidnight(range.date) + DAY_SECONDS;
  const channels = plant?.channels
    .filter((channel) => channel.group !== "incomer")
    .map((channel) => channel.code)
    .join(",");
  const series = useQuery({
    ...clockQuery(sim, "energy", range?.date, range?.span),
    enabled: sim !== undefined && range !== null && channels !== undefined,
    queryFn: () =>
      apiGet("/api/energy/series", {
        query: { from: fromTs, to: toTs, channels, as_of: sim?.now_ts },
      }),
  });
  const demand = useQuery({
    ...clockQuery(sim, "energy-demand", range?.date, range?.span),
    enabled: sim !== undefined && range !== null,
    queryFn: () =>
      apiGet("/api/energy/demand", { query: { from: fromTs, to: toTs, as_of: sim?.now_ts } }),
  });

  const error = simQuery.error ?? plantQuery.error ?? series.error ?? demand.error;
  if (error !== null) return <LoadError error={error} />;
  if (sim === undefined || plant === undefined || range === null) return <Loading />;

  return (
    <div className="space-y-8">
      <h1 className="font-display text-[24px] leading-8 font-semibold md:text-[36px] md:leading-[44px]">
        Energy by machine
      </h1>
      <RangePicker range={range} minDate={FIRST_DATE} maxDate={sim.date} onChange={setChosen} />
      {range.span === "day" && (
        <section>
          <h2 className="mb-3 font-display text-[21px] leading-7 font-semibold">
            Tariff hours and furnace heats
          </h2>
          <TodayStrip date={range.date} />
        </section>
      )}
      {series.data === undefined ? (
        <Loading />
      ) : (
        <Loads response={series.data} plant={plant} sim={sim} range={range} />
      )}
      {demand.data !== undefined && <PowerFactorDemand summary={demand.data} />}
    </div>
  );
}

function Loads({
  response,
  plant,
  sim,
  range,
}: {
  response: EnergySeriesResponseDto;
  plant: PlantDto;
  sim: SimStatusDto;
  range: DateRange;
}) {
  const [shown, setShown] = useState<LoadGroup[]>(LOAD_GROUPS.map(({ group }) => group));
  const segments = useMemo(() => tariffSegments(plant.tariff_segments), [plant]);
  const loads = useMemo(() => groupLoads(response, plant.channels), [response, plant]);
  const options = useMemo(
    () => loadStackOptions(loads, segments, plant.demand_limit_kw, shown),
    [loads, segments, plant, shown],
  );
  if (loads.ts.length === 0) {
    return (
      <p className="max-w-[72ch] text-lichen">
        There is no energy data for this {range.span} yet. It appears as the simulated plant runs.
      </p>
    );
  }
  const totals = groupTotals(loads, segments);
  const period =
    range.span === "day"
      ? range.date === sim.date
        ? "Today"
        : `On ${formatPlantDate(plantMidnight(range.date))}`
      : `In the week to ${formatPlantDate(plantMidnight(range.date))}`;
  return (
    <>
      <ChartPanel
        title="Power by load group, kW"
        summary={loadSummary(period, totals, peakDemandKw(loads), plant.demand_limit_kw)}
        options={options}
        table={<LoadTable loads={loads} />}
        controls={<GroupLegend shown={shown} onChange={setShown} />}
      />
      <GroupTable totals={totals} />
    </>
  );
}

/** The chart's legend: each load group can be switched off, so a small one can be seen alone. */
function GroupLegend({
  shown,
  onChange,
}: {
  shown: LoadGroup[];
  onChange: (shown: LoadGroup[]) => void;
}) {
  return (
    <div role="group" aria-label="Load groups shown" className="mt-3 flex flex-wrap gap-2">
      {LOAD_GROUPS.map(({ group, label }) => {
        const on = shown.includes(group);
        return (
          <button
            key={group}
            type="button"
            aria-pressed={on}
            // The last group shown stays on, so the chart is never empty.
            disabled={on && shown.length === 1}
            onClick={() => onChange(on ? shown.filter((g) => g !== group) : [...shown, group])}
            className={`flex min-h-11 items-center gap-2 rounded-control border px-3 text-sm ${
              on
                ? "border-forest text-forest"
                : "border-rule text-lichen hover:border-lichen hover:text-forest"
            }`}
          >
            <span
              aria-hidden
              className="size-3 rounded-chip"
              style={{
                background: on ? SERIES_COLORS[group] : "transparent",
                outline: `1px solid ${SERIES_COLORS[group]}`,
              }}
            />
            {label}
          </button>
        );
      })}
    </div>
  );
}

function loadSummary(
  period: string,
  totals: GroupTotal[],
  peakKw: number,
  limitKw: number,
): string {
  const plantKwh = totals.reduce((sum, total) => sum + total.kwh, 0);
  const largest = [...totals].sort((a, b) => b.kwh - a.kwh)[0];
  const limit =
    peakKw <= limitKw ? `below the ${limitKw} kW limit` : `above the ${limitKw} kW limit`;
  return (
    `${period} the plant used ${formatKwh(plantKwh)}, ${formatPct(largest.share)} of it in ` +
    `${largest.label.toLowerCase()}. The highest 15-minute demand was ${Math.round(peakKw)} kW, ` +
    `${limit}.`
  );
}

function GroupTable({ totals }: { totals: GroupTotal[] }) {
  const kwh = totals.reduce((sum, total) => sum + total.kwh, 0);
  const inr = totals.reduce((sum, total) => sum + total.inr, 0);
  return (
    <section>
      <h2 className="mb-3 font-display text-[21px] leading-7 font-semibold">By load group</h2>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[480px] text-sm">
          <thead className="text-left text-lichen">
            <tr className="border-b border-rule">
              <th className="py-2 font-medium">Load group</th>
              <th className="py-2 text-right font-medium">Energy</th>
              <th className="py-2 text-right font-medium">Cost</th>
              <th className="py-2 text-right font-medium">Share</th>
            </tr>
          </thead>
          <tbody>
            {totals.map((total) => (
              <tr key={total.group} className="border-b border-rule">
                <td className="py-2">{total.label}</td>
                <td className="py-2 text-right">{formatKwh(total.kwh)}</td>
                <td className="py-2 text-right">{formatInr(total.inr)}</td>
                <td className="py-2 text-right">{formatPct(total.share)}</td>
              </tr>
            ))}
          </tbody>
          <tfoot className="font-medium">
            <tr>
              <td className="py-2">Plant</td>
              <td className="py-2 text-right">{formatKwh(kwh)}</td>
              <td className="py-2 text-right">{formatInr(inr)}</td>
              <td className="py-2 text-right">{formatPct(1)}</td>
            </tr>
          </tfoot>
        </table>
      </div>
      <p className="mt-2 text-sm text-lichen">
        Cost at the Time-of-Day price of each hour. Simulated.
      </p>
    </section>
  );
}

function LoadTable({ loads }: { loads: LoadSeries }) {
  return (
    <table className="w-full min-w-[560px] text-sm">
      <caption className="sr-only">Average power by load group, kW</caption>
      <thead className="text-left text-lichen">
        <tr className="border-b border-rule">
          <th className="py-2 font-medium">Time</th>
          {LOAD_GROUPS.map(({ group, label }) => (
            <th key={group} className="py-2 text-right font-medium">
              {label}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {loadTable(loads).map((row) => (
          <tr key={row.label} className="border-b border-rule">
            <td className="py-1">{row.label}</td>
            {LOAD_GROUPS.map(({ group }) => (
              <td key={group} className="py-1 text-right">
                {row.kw[group].toFixed(1)}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Loading() {
  return <PanelSkeleton label="Loading" />;
}

function LoadError({ error }: { error: Error }) {
  return (
    <p
      role="alert"
      className="max-w-[72ch] rounded-panel border border-brick bg-paper p-4 text-brick"
    >
      {error instanceof ApiError ? error.message : SERVER_UNREACHABLE}
    </p>
  );
}
