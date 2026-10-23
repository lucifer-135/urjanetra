import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { MV_DAY } from "../test/fixtures";
import { GuardrailTimeline } from "./GuardrailTimeline";

const DAYS = [
  { ...MV_DAY, date: "2026-03-21", state: "holds" as const },
  { ...MV_DAY, date: "2026-03-22", state: "not_applicable" as const },
  { ...MV_DAY, date: "2026-03-23", state: "checking" as const },
  {
    ...MV_DAY,
    date: "2026-03-26",
    state: "drifts" as const,
    reasons: ["The rejection rate was 5.1% over the last 3 working days, above the limit."],
  },
];

describe("GuardrailTimeline", () => {
  it("names every cell with its date and state word", () => {
    render(<GuardrailTimeline days={DAYS} />);

    const cells = screen.getAllByRole("listitem");
    expect(cells.map((cell) => cell.getAttribute("aria-label"))).toEqual([
      "Saturday 21 March: Holds",
      "Sunday 22 March: No production",
      "Monday 23 March: Checking",
      "Thursday 26 March: Drifts. The rejection rate was 5.1% over the last 3 working days, " +
        "above the limit.",
    ]);
  });
});
