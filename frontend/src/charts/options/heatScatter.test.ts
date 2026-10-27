import { describe, expect, it } from "vitest";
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
  markLine: {
    data: { xAxis: number; name: string; label: { align: string; offset: [number, number] } }[];
  };
};

describe("heatScatterOptions", () => {
  const options = heatScatterOptions(HEATS, 15, 13);
  const [series] = options.series as ScatterSeries[];

  it("draws the target and the best quarter of heats", () => {
    expect(series.markLine.data).toEqual([
      expect.objectContaining({ xAxis: 15, name: "Target 15 min" }),
      expect.objectContaining({ xAxis: 13, name: "Best quarter 13 min" }),
    ]);
  });

  it("stacks the two line labels so they do not overlap, running right from the left half", () => {
    const [target, best] = series.markLine.data;
    // Both start at their line. The best quarter (13 min) is the left line, so its label sits a
    // row higher and passes over the target line.
    expect(target.label).toMatchObject({ align: "left", offset: [0, 0] });
    expect(best.label).toMatchObject({ align: "left", offset: [0, -16] });

    // With the target left of the best quarter, the target's label is the raised one.
    const [lowTarget, lowBest] = (heatScatterOptions(HEATS, 10, 12).series as ScatterSeries[])[0]
      .markLine.data;
    expect(lowTarget.label.offset).toEqual([0, -16]);
    expect(lowBest.label.offset).toEqual([0, 0]);
  });

  it("runs the labels left when the lines are near the right edge of a short day", () => {
    const shortHolds = [heat(1, "F1", 240, 50, 12), heat(2, "F1", 370, 50, 16)];
    const [target, best] = (heatScatterOptions(shortHolds, 15, 13).series as ScatterSeries[])[0]
      .markLine.data;
    // Both labels end at their line; the target line's label is raised to pass over the other.
    expect(target.label).toMatchObject({ align: "right", offset: [0, -16] });
    expect(best.label).toMatchObject({ align: "right", offset: [0, 0] });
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
