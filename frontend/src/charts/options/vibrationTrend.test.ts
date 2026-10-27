import { describe, expect, it } from "vitest";
import { CHART_COLORS } from "../theme";
import type { MachineSeriesDto } from "../../api/types";
import { at } from "../../test/fixtures";
import { vibrationTrendOptions } from "./vibrationTrend";

const SERIES: MachineSeriesDto = {
  motor_id: "M-SAND",
  ts: [at(600), at(610), at(620)],
  vib_mm_s: [1.9, 2.1, 2.0],
  temp_c: [55, 56, 56],
  kw: [20, 21, 20],
};

type LineSeries = {
  data: [number, number][];
  sampling: string;
  markLine: { data: { yAxis: number; name: string }[] };
};

describe("vibrationTrendOptions", () => {
  const options = vibrationTrendOptions(SERIES, 2.8, 4.5, CHART_COLORS.light);
  const [series] = options.series as LineSeries[];

  it("draws the warning and alarm levels as horizontal lines", () => {
    expect(series.markLine.data).toEqual([
      expect.objectContaining({ yAxis: 2.8, name: "Warning 2.8 mm/s" }),
      expect.objectContaining({ yAxis: 4.5, name: "Alarm 4.5 mm/s" }),
    ]);
  });

  it("plots each reading in milliseconds", () => {
    expect(series.data[0]).toEqual([at(600) * 1000, 1.9]);
    expect(series.sampling).toBe("lttb");
  });
});
