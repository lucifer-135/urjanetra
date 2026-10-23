import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { MV_SUMMARY } from "../test/fixtures";
import { SavingsTotals } from "./SavingsTotals";

describe("SavingsTotals", () => {
  it("shows the verified totals in lakh with the verified chip", () => {
    render(<SavingsTotals summary={MV_SUMMARY} />);

    expect(screen.getByText("30,000 kWh")).toBeInTheDocument();
    expect(screen.getByText("₹2.3 lakh")).toBeInTheDocument();
    expect(screen.getByText("₹1.2 lakh")).toBeInTheDocument();
    expect(screen.getByText("21.8 t")).toBeInTheDocument();
    expect(screen.getByText("Verified in simulation")).toBeInTheDocument();
    expect(
      screen.getByText("Only days that passed the guardrails are counted.", { exact: false }),
    ).toBeInTheDocument();
  });
});
