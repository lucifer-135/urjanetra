import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { GLOSSARY } from "../lib/glossary";
import { DEMAND_FAULT_DAY, DEMAND_HEALTHY_WEEK } from "../test/fixtures";
import { PowerFactorDemand } from "./PowerFactorDemand";

describe("PowerFactorDemand", () => {
  it("warns when the power factor is low and a block passed the demand target", () => {
    render(<PowerFactorDemand summary={DEMAND_FAULT_DAY} />);

    // 0.906 rounds down, so the figure never reads higher than the real power factor.
    expect(screen.getByText("0.90")).toBeInTheDocument();
    expect(screen.getByText("1,061 kVA")).toBeInTheDocument();
    expect(screen.getByText(/below 0.95/)).toBeInTheDocument();
    // 61 kVA above the target at ₹400 per kVA.
    expect(screen.getByText(/adds about ₹24,400 to the month's bill/)).toBeInTheDocument();
    expect(screen.queryByRole("table")).toBeNull();
  });

  it("never shows the alert level itself for a power factor just below it", () => {
    render(<PowerFactorDemand summary={{ ...DEMAND_FAULT_DAY, power_factor: 0.9496 }} />);

    expect(screen.getByText("0.94")).toBeInTheDocument();
    expect(screen.getByText(/below 0.95/)).toBeInTheDocument();
  });

  it("explains power factor and kVA where their figures are", () => {
    render(<PowerFactorDemand summary={DEMAND_FAULT_DAY} />);

    expect(screen.getByRole("button", { name: "Power factor" })).toHaveAccessibleDescription(
      GLOSSARY.powerFactor,
    );
    expect(
      screen.getByRole("button", { name: "Highest 15-minute demand" }),
    ).toHaveAccessibleDescription(GLOSSARY.kva);
  });

  it("lists each day of a week that stayed within its limits", () => {
    render(<PowerFactorDemand summary={DEMAND_HEALTHY_WEEK} />);

    expect(screen.getByText(/Both stayed within their limits/)).toBeInTheDocument();
    const table = screen.getByRole("table", { name: "Power factor and highest demand by day" });
    expect(within(table).getAllByRole("row")).toHaveLength(3);
    expect(within(table).getByRole("row", { name: /11 March/ })).toHaveTextContent("968 kVA");
  });

  it("says so when the meter reports no reactive power", () => {
    render(
      <PowerFactorDemand
        summary={{
          ...DEMAND_HEALTHY_WEEK,
          power_factor: null,
          max_kva: null,
          max_kva_ts: null,
          days: [],
        }}
      />,
    );

    expect(screen.getByText(/does not report reactive power/)).toBeInTheDocument();
  });
});
