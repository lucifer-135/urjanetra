import { describe, expect, it } from "vitest";
import { CHART_COLORS } from "../theme";
import { heat } from "../../test/fixtures";
import { bestQuartileMin, heatScatterOptions } from "./heatScatter";

const HEATS = [
  heat(1, "F1", 240, 50, 12),
  heat(2, "F1", 370, 50, 14),
  heat(3, "F2", 450, 50, 31),
  heat(4, "F1", 570, 52, 18),
];

type ScatterSeries = {
  data: { name: string; value: [number, number]; itemStyle: { borderColor: string } }[];
  markLine: { data: { xAxis: number; name: string }[] };
};

describe("heatScatterOptions", () => {
  const options = heatScatterOptions(HEATS, 15, 13, CHART_COLORS.light);
  const [series] = options.series as ScatterSeries[];

  it("draws the target and the best quarter of heats", () => {
    expect(series.markLine.data).toEqual([
      expect.objectContaining({ xAxis: 15, name: "Target 15 min" }),
      expect.objectContaining({ xAxis: 13, name: "Best quarter 13 min" }),
    ]);
  });

  it("outlines heats held longer than the target in Brick", () => {
    const outlines = Object.fromEntries(
      series.data.map((point) => [point.name, point.itemStyle.borderColor]),
    );

    expect(outlines["D066-H03"]).toBe("#a8321e");
    expect(outlines["D066-H04"]).toBe("#a8321e");
    expect(outlines["D066-H01"]).not.toBe("#a8321e");
  });

  it("places each heat by holding minutes and kWh per tonne", () => {
    expect(series.data[0].value).toEqual([12, 652]);
  });
});

describe("bestQuartileMin", () => {
  it("is the holding time the best quarter of heats stay within", () => {
    // Eight heats: the best quarter is the two shortest, held 10 and 12 minutes.
    expect(bestQuartileMin([31, 12, 14, 16, 20, 10, 30, 40])).toBe(12);
  });
});
