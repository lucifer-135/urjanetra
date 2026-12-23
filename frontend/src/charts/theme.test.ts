import { LineChart } from "echarts/charts";
import { GridComponent, MarkAreaComponent } from "echarts/components";
import * as echarts from "echarts/core";
import { SVGRenderer } from "echarts/renderers";
import { describe, expect, it } from "vitest";
import { MV_DAY } from "../test/fixtures";
import { mvOptions } from "./options/mv";
import { THEME_NAME } from "./theme";

echarts.use([LineChart, GridComponent, MarkAreaComponent, SVGRenderer]);

const DAYS = [
  { ...MV_DAY, date: "2026-03-23" },
  { ...MV_DAY, date: "2026-03-24" },
  { ...MV_DAY, date: "2026-03-25" },
];

/** ECharts applies a highlight on the next frame, so the test has to let two frames pass. */
async function nextDrawing(): Promise<void> {
  for (let frame = 0; frame < 2; frame += 1) {
    await new Promise((resolve) => requestAnimationFrame(resolve));
  }
}

describe("the shared chart theme", () => {
  it("keeps the colours when the pointer is over a chart, so they still match the legend", async () => {
    const container = document.createElement("div");
    const size = { width: 600, height: 300 };
    const chart = echarts.init(container, THEME_NAME, { renderer: "svg", ...size });
    // ECharts adds an empty path for the hover point of a line without symbols; it draws nothing.
    const coloursDrawn = () =>
      Array.from(container.querySelectorAll("path"))
        .filter((path) => path.getAttribute("d") !== "")
        .map((path) => [path.getAttribute("fill"), path.getAttribute("stroke")]);

    chart.setOption(mvOptions(DAYS));
    await nextDrawing();
    const atRest = coloursDrawn();
    chart.dispatchAction({ type: "highlight", seriesIndex: [0, 1, 2], dataIndex: 1 });
    await nextDrawing();
    const pointedAt = coloursDrawn();
    chart.dispose();

    expect(atRest).toContainEqual(["#e3efe6", null]);
    expect(pointedAt).toEqual(atRest);
  });
});
