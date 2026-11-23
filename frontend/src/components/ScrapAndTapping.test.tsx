import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { heat } from "../test/fixtures";
import { ScrapAndTapping } from "./ScrapAndTapping";

describe("ScrapAndTapping", () => {
  it("compares energy per tonne by scrap grade and totals the superheat energy", () => {
    const heats = [
      { ...heat(1, "F1", 360), scrap_grade: "clean" as const, kwh: 600, liquid_t: 1 },
      { ...heat(2, "F1", 480), scrap_grade: "clean" as const, kwh: 620, liquid_t: 1 },
      { ...heat(3, "F2", 360), scrap_grade: "rusty" as const, kwh: 1320, liquid_t: 2 },
    ];

    render(<ScrapAndTapping heats={heats} />);

    const table = screen.getByRole("table", { name: "Energy per tonne by scrap grade" });
    expect(within(table).getByRole("row", { name: /Clean/ })).toHaveTextContent("610 kWh/t");
    // 660 kWh/t against 610 for clean scrap.
    expect(within(table).getByRole("row", { name: /Rusty/ })).toHaveTextContent("+50 kWh/t");
    expect(within(table).queryByRole("row", { name: /Mixed/ })).toBeNull();
    // 3 × 4.7 kWh of 2,540 kWh.
    expect(screen.getByText(/used 14 kWh, 0.6% of the furnace energy/)).toBeInTheDocument();
  });
});
