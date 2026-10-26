import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ChartPanel } from "./ChartPanel";

// ECharts needs a canvas, which the test DOM does not have.
vi.mock("./useChart", () => ({ useChart: () => ({ current: null }) }));

const SUMMARY = "The daily median vibration went from 1.5 to 1.5 mm/s over these days.";

describe("ChartPanel", () => {
  it("switches between the chart and its table, naming the view the button shows next", async () => {
    render(
      <ChartPanel
        title="Vibration over the last 14 days, mm/s"
        summary={SUMMARY}
        options={{}}
        table={<table aria-label="Vibration by day" />}
      />,
    );

    expect(screen.getByRole("img", { name: SUMMARY })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Show as table" }));

    expect(screen.getByRole("table", { name: "Vibration by day" })).toBeInTheDocument();
    expect(screen.queryByRole("img", { name: SUMMARY })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Show as chart" }));

    expect(screen.getByRole("img", { name: SUMMARY })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Show as table" })).toBeInTheDocument();
  });
});
