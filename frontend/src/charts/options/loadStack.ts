// The Energy page's stacked load chart: plant power by load group, with the tariff bands
// behind it and the demand limit across it (DESIGN.md sections 8.2 and 10).
import type { EChartsCoreOption } from "echarts/core";
import type { ChannelDto, EnergySeriesResponseDto } from "../../api/types";
import { segmentAt, type Segment, type TariffSlot } from "../../lib/dayStrip";
import {
  formatKw,
  formatPlantDate,
  formatPlantTime,
  plantIsoDate,
  plantMidnight,
  plantMinuteOfDay,
} from "../../lib/format";
import { COLORS, SERIES_COLORS } from "../theme";

export type LoadGroup = keyof typeof SERIES_COLORS;

export const LOAD_GROUPS: readonly { group: LoadGroup; label: string }[] = [
  { group: "furnace", label: "Furnaces" },
  { group: "air", label: "Compressed air" },
  { group: "sand_fettling", label: "Sand plant and fettling" },
  { group: "pumps", label: "Cooling pumps" },
  { group: "lighting_misc", label: "Lighting and misc" },
];

/** Plant power by load group at each time of a range. */
export type LoadSeries = {
  resolution: EnergySeriesResponseDto["resolution"];
  fromTs: number;
  toTs: number;
  ts: number[];
  kw: Record<LoadGroup, number[]>;
};

export type GroupTotal = {
  group: LoadGroup;
  label: string;
  kwh: number;
  inr: number;
  share: number;
};

const HOURS_PER_POINT: Record<LoadSeries["resolution"], number> = {
  "1m": 1 / 60,
  "15m": 0.25,
  "1h": 1,
};
const DAY_SECONDS = 86_400;
// Normal hours have no band.
const BAND_COLORS: Record<TariffSlot, string | null> = {
  peak: COLORS.peakBand,
  solar: COLORS.sunBand,
  normal: null,
};

/** Adds each load group's channels together; the incomer is left out, as it is the total. */
export function groupLoads(response: EnergySeriesResponseDto, channels: ChannelDto[]): LoadSeries {
  const groupOf = new Map(channels.map((channel) => [channel.code, channel.group]));
  const ts = [...new Set(response.series.flatMap((series) => series.ts))].sort((a, b) => a - b);
  const index = new Map(ts.map((time, position) => [time, position]));
  const zeros = () => ts.map(() => 0);
  const kw: Record<LoadGroup, number[]> = {
    furnace: zeros(),
    air: zeros(),
    sand_fettling: zeros(),
    pumps: zeros(),
    lighting_misc: zeros(),
  };
  for (const series of response.series) {
    const group = groupOf.get(series.channel);
    if (group === undefined || !isLoadGroup(group)) continue;
    series.ts.forEach((time, position) => {
      const at = index.get(time);
      if (at !== undefined) kw[group][at] += series.kw[position];
    });
  }
  return {
    resolution: response.resolution,
    fromTs: response.from_ts,
    toTs: response.to_ts,
    ts,
    kw,
  };
}

/** Energy, cost and share of each load group, the cost at each point's tariff price. */
export function groupTotals(loads: LoadSeries, segments: Segment[]): GroupTotal[] {
  const hours = HOURS_PER_POINT[loads.resolution];
  const prices = loads.ts.map((time) => segmentAt(plantMinuteOfDay(time), segments)?.price ?? 0);
  const totals = LOAD_GROUPS.map(({ group, label }) => {
    const kw = loads.kw[group];
    return {
      group,
      label,
      kwh: kw.reduce((sum, value) => sum + value * hours, 0),
      inr: kw.reduce((sum, value, at) => sum + value * hours * prices[at], 0),
    };
  });
  const plantKwh = totals.reduce((sum, total) => sum + total.kwh, 0);
  return totals.map((total) => ({ ...total, share: plantKwh > 0 ? total.kwh / plantKwh : 0 }));
}

/** Plant power: the sum of the load groups at each time. */
export function plantKw(loads: LoadSeries): number[] {
  return loads.ts.map((_, at) =>
    LOAD_GROUPS.reduce((sum, { group }) => sum + loads.kw[group][at], 0),
  );
}

/** `shown` lists the load groups to draw (all by default), so one group can be seen alone. */
export function loadStackOptions(
  loads: LoadSeries,
  segments: Segment[],
  demandLimitKw: number,
  shown: readonly LoadGroup[] = LOAD_GROUPS.map(({ group }) => group),
): EChartsCoreOption {
  const oneDay = loads.toTs - loads.fromTs <= DAY_SECONDS;
  const firstMidnight = plantMidnight(plantIsoDate(loads.fromTs));
  const midnights: number[] = [];
  for (let midnight = firstMidnight; midnight < loads.toTs; midnight += DAY_SECONDS) {
    midnights.push(midnight);
  }
  const bands = midnights.flatMap((midnight) =>
    segments.flatMap((segment) => {
      const color = BAND_COLORS[segment.slot];
      if (color === null) return [];
      return [
        [
          { xAxis: (midnight + segment.startMin * 60) * 1000, itemStyle: { color } },
          { xAxis: (midnight + segment.endMin * 60) * 1000 },
        ],
      ];
    }),
  );
  // Single days get ticks at the tariff boundaries, the times that matter for cost.
  const ticks = oneDay
    ? [...new Set([0, ...segments.map((segment) => segment.endMin)])].map(
        (minute) => (firstMidnight + minute * 60) * 1000,
      )
    : midnights.map((midnight) => midnight * 1000);

  return {
    animation: false,
    grid: { left: 56, right: 16, top: 24, bottom: 32 },
    tooltip: {
      trigger: "axis",
      formatter: (points: { seriesName: string; value: [number, number] }[]) => {
        const time = points.length > 0 ? formatPlantTime(points[0].value[0] / 1000) : "";
        const lines = points.map((point) => `${point.seriesName}: ${point.value[1].toFixed(1)} kW`);
        return [`At ${time}`, ...lines].join("<br/>");
      },
    },
    xAxis: {
      type: "time",
      min: loads.fromTs * 1000,
      max: loads.toTs * 1000,
      axisLabel: {
        customValues: ticks,
        // On a phone 17 and 18 have no room side by side.
        hideOverlap: true,
        // The day's last tick is the next midnight, which belongs to this day as 24.
        formatter: (value: number) =>
          oneDay
            ? value >= loads.toTs * 1000
              ? "24"
              : formatPlantTime(value / 1000).slice(0, 2)
            : formatPlantDate(value / 1000)
                .split(" ")
                .slice(0, 2)
                .join(" "),
      },
    },
    yAxis: { type: "value", name: "kW" },
    series: LOAD_GROUPS.filter(({ group }) => shown.includes(group)).map(
      ({ group, label }, position) => ({
        name: label,
        type: "line",
        stack: "plant",
        color: SERIES_COLORS[group],
        areaStyle: { color: SERIES_COLORS[group], opacity: 0.9 },
        lineStyle: { width: 0 },
        symbol: "none",
        sampling: "lttb",
        data: loads.ts.map((time, at) => [time * 1000, loads.kw[group][at]]),
        // The bands and the limit belong to the whole chart, so the first series carries them.
        ...(position === 0
          ? {
              markArea: { silent: true, data: bands },
              markLine: {
                silent: true,
                symbol: "none",
                lineStyle: { color: COLORS.brick, type: "dashed", width: 1 },
                // Inside the plot, so the label is not cut off at the chart's right edge.
                label: {
                  formatter: `Demand limit ${formatKw(demandLimitKw)}`,
                  position: "insideEndTop",
                  color: COLORS.brick,
                },
                data: [{ yAxis: demandLimitKw }],
              },
            }
          : {}),
      }),
    ),
  };
}

function isLoadGroup(value: string): value is LoadGroup {
  return LOAD_GROUPS.some(({ group }) => group === value);
}

/**
 * The highest 15-minute plant demand, the measure the demand limit applies to. One-minute
 * data is averaged into 15-minute blocks first.
 */
export function peakDemandKw(loads: LoadSeries): number {
  const kw = plantKw(loads);
  if (loads.resolution !== "1m") return Math.max(0, ...kw);
  const blocks = new Map<number, number[]>();
  loads.ts.forEach((time, at) => {
    const block = time - (time % (15 * 60));
    blocks.set(block, [...(blocks.get(block) ?? []), kw[at]]);
  });
  const averages = [...blocks.values()].map(
    (values) => values.reduce((sum, value) => sum + value, 0) / values.length,
  );
  return Math.max(0, ...averages);
}

export type LoadTableRow = { label: string; kw: Record<LoadGroup, number> };

/** Average power by load group per hour of a day, or per day of a week, for the table view. */
export function loadTable(loads: LoadSeries): LoadTableRow[] {
  const oneDay = loads.toTs - loads.fromTs <= DAY_SECONDS;
  const bucketSeconds = oneDay ? 3600 : DAY_SECONDS;
  const first = oneDay ? loads.fromTs : plantMidnight(plantIsoDate(loads.fromTs));
  const rows = new Map<number, { count: number; kw: Record<LoadGroup, number> }>();
  loads.ts.forEach((time, at) => {
    const bucket = first + Math.floor((time - first) / bucketSeconds) * bucketSeconds;
    const row = rows.get(bucket) ?? {
      count: 0,
      kw: { furnace: 0, air: 0, sand_fettling: 0, pumps: 0, lighting_misc: 0 },
    };
    row.count += 1;
    for (const { group } of LOAD_GROUPS) row.kw[group] += loads.kw[group][at];
    rows.set(bucket, row);
  });
  return [...rows.entries()].map(([bucket, row]) => ({
    label: oneDay ? formatPlantTime(bucket) : formatPlantDate(bucket),
    kw: {
      furnace: row.kw.furnace / row.count,
      air: row.kw.air / row.count,
      sand_fettling: row.kw.sand_fettling / row.count,
      pumps: row.kw.pumps / row.count,
      lighting_misc: row.kw.lighting_misc / row.count,
    },
  }));
}
