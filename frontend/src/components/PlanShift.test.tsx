import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { tariffSegments } from "../lib/dayStrip";
import { planned, PLANT_SEGMENTS, schedulePlan } from "../test/fixtures";
import { PlanShift } from "./PlanShift";

const SEGMENTS = tariffSegments(PLANT_SEGMENTS);
// Two heats in the evening peak, moved into solar hours.
const PLAN = schedulePlan({
  plan_date: "2026-03-11",
  habit_heats: [planned(1, "F1", 1100), planned(2, "F2", 1180)],
  heats: [planned(1, "F1", 600), planned(2, "F2", 700)],
  habit_cost_inr: 57_400,
  plan_cost_inr: 53_000,
  habit_shares: { peak: 0.32, solar: 0.36, normal: 0.32 },
  shares: { peak: 0.09, solar: 0.51, normal: 0.4 },
});

function lessMotion(reduce: boolean) {
  vi.stubGlobal(
    "matchMedia",
    vi.fn((query: string) => ({
      matches: reduce && query.includes("prefers-reduced-motion"),
      media: query,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    })),
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("PlanShift", () => {
  it("compares the usual pattern with the plan, on request", async () => {
    lessMotion(true);
    render(<PlanShift plan={PLAN} segments={SEGMENTS} />);

    expect(screen.getByRole("radio", { name: "Melting plan" })).toBeChecked();
    expect(
      screen.getByRole("figure", { name: "Melting plan: 2 heats (2 in solar hours)." }),
    ).toBeInTheDocument();
    expect(screen.getByText("₹4,400 less")).toBeInTheDocument();
    expect(screen.getByText("9.0%")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("radio", { name: "Usual pattern" }));

    expect(
      screen.getByRole("figure", { name: "Usual pattern: 2 heats (2 in peak hours)." }),
    ).toBeInTheDocument();
    expect(screen.getByText("32.0%")).toBeInTheDocument();
  });

  it("starts from the usual pattern and moves to the plan by itself", async () => {
    lessMotion(false);
    render(<PlanShift plan={PLAN} segments={SEGMENTS} />);

    expect(screen.getByRole("radio", { name: "Usual pattern" })).toBeChecked();
    expect(
      await screen.findByRole("figure", { name: /^Melting plan:/ }, { timeout: 3000 }),
    ).toBeInTheDocument();
  });
});
