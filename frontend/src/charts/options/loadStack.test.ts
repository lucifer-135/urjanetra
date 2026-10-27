import { describe, expect, it } from "vitest";
import { CHART_COLORS } from "../theme";
import type { ChannelDto, EnergySeriesResponseDto } from "../../api/types";
import { tariffSegments } from "../../lib/dayStrip";
import { at, DAY_START, PLANT_SEGMENTS } from "../../test/fixtures";
import { groupLoads, groupTotals, loadStackOptions, peakDemandKw } from "./loadStack";

const CHANNELS: ChannelDto[] = [
  { code: "INC", name: "Main incomer", group: "incomer", derived: false },
  { code: "F1", name: "Induction furnace 1", group: "furnace", derived: false },
  { code: "F2", name: "Induction furnace 2", group: "furnace", derived: false },
  { code: "AIR", name: "Air compressor", group: "air", derived: false },
  { code: "SAND", name: "Sand plant", group: "sand_fettling", derived: false },
  { code: "FETT", name: "Fettling and shot blasting", group: "sand_fettling", derived: false },
  { code: "PUMP", name: "Furnace cooling pumps", group: "pumps", derived: false },
  { code: "MISC", name: "Lighting and misc", group: "lighting_misc", derived: true },
];

// Two 15-minute points: 09:00 (solar hours) and 18:00 (peak hours).
const TIMES = [at(9 * 60), at(18 * 60)];
const RESPONSE: EnergySeriesResponseDto = {
  resolution: "15m",
  from_ts: DAY_START,
  to_ts: DAY_START + 86_400,
  series: [
    { channel: "F1", ts: TIMES, kw: [600, 0] },
    { channel: "F2", ts: TIMES, kw: [0, 600] },
    { channel: "AIR", ts: TIMES, kw: [40, 40] },
    { channel: "SAND", ts: TIMES, kw: [30, 10] },
    { channel: "FETT", ts: TIMES, kw: [20, 0] },
    { channel: "PUMP", ts: TIMES, kw: [15, 15] },
    { channel: "MISC", ts: TIMES, kw: [8, 12] },
  ],
};
const SEGMENTS = tariffSegments(PLANT_SEGMENTS);

type SeriesOption = {
  name: string;
  color: string;
  stack: string;
  sampling: string;
  markArea?: { data: [{ itemStyle: { color: string } }, unknown][] };
  markLine?: { data: { yAxis: number }[] };
};

describe("groupLoads", () => {
  it("adds each load group's channels together", () => {
    const loads = groupLoads(RESPONSE, CHANNELS);

    expect(loads.kw.furnace).toEqual([600, 600]);
    expect(loads.kw.sand_fettling).toEqual([50, 10]);
    expect(loads.ts).toEqual(TIMES);
  });
});

describe("groupTotals", () => {
  it("prices each group's energy at the tariff of its hour", () => {
    const totals = groupTotals(groupLoads(RESPONSE, CHANNELS), SEGMENTS);
    const furnace = totals.find((total) => total.group === "furnace");

    // 600 kW for 15 minutes in solar hours (Rs 6.00) and in peak hours (Rs 9.00).
    expect(furnace?.kwh).toBeCloseTo(300);
    expect(furnace?.inr).toBeCloseTo(150 * 6 + 150 * 9);
    expect(totals.reduce((sum, total) => sum + total.share, 0)).toBeCloseTo(1);
  });
});

describe("loadStackOptions", () => {
  const options = loadStackOptions(
    groupLoads(RESPONSE, CHANNELS),
    SEGMENTS,
    1187,
    CHART_COLORS.light,
  );
  const series = options.series as SeriesOption[];

  it("stacks the five load groups in the design's order and colours", () => {
    expect(series.map((s) => [s.name, s.color])).toEqual([
      ["Furnaces", "#f0a830"],
      ["Compressed air", "#56b4e9"],
      ["Sand plant and fettling", "#cc79a7"],
      ["Cooling pumps", "#0072b2"],
      ["Lighting and misc", "#8c9a93"],
    ]);
    expect(new Set(series.map((s) => s.stack)).size).toBe(1);
  });

  it("samples every series with LTTB", () => {
    expect(series.every((s) => s.sampling === "lttb")).toBe(true);
  });

  it("puts the tariff bands behind the data", () => {
    const colours = series[0].markArea?.data.map(([start]) => start.itemStyle.color);

    expect(colours).toEqual(["#a8321e24", "#f6e3a6", "#a8321e24"]);
  });

  it("draws the demand limit", () => {
    expect(series[0].markLine?.data).toEqual([expect.objectContaining({ yAxis: 1187 })]);
  });
});

describe("peakDemandKw", () => {
  it("is the highest 15-minute plant demand", () => {
    // 713 kW at 09:00 and 677 kW at 18:00 across the five groups.
    expect(peakDemandKw(groupLoads(RESPONSE, CHANNELS))).toBeCloseTo(713);
  });
});

describe("loadStackOptions with groups switched off", () => {
  it("stacks only the groups shown, and keeps the bands and the limit", () => {
    const options = loadStackOptions(
      groupLoads(RESPONSE, CHANNELS),
      SEGMENTS,
      1187,
      CHART_COLORS.light,
      ["air"],
    );
    const series = options.series as SeriesOption[];

    expect(series.map((s) => s.name)).toEqual(["Compressed air"]);
    expect(series[0].markArea?.data).toHaveLength(3);
    expect(series[0].markLine?.data).toEqual([expect.objectContaining({ yAxis: 1187 })]);
  });
});
