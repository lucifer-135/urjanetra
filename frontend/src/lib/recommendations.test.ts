import { describe, expect, it } from "vitest";
import { recommendationDetail } from "../test/fixtures";
import { expectedEffect } from "./recommendations";

describe("expectedEffect", () => {
  const savesMoneyOnly = { expected_kwh_per_day: 0, expected_inr_per_day: 4151 };

  it("says that a melting plan saves money by using cheaper hours", () => {
    const plan = recommendationDetail({ ...savesMoneyOnly, action_code: "A6" });

    expect(expectedEffect(plan)).toBe(
      "The same energy in cheaper hours, so the cost falls and the energy does not.",
    );
  });

  it("says that a power factor repair saves money by lowering the billed kVAh", () => {
    const repair = recommendationDetail({ ...savesMoneyOnly, action_code: "A12" });

    expect(expectedEffect(repair)).toBe(
      "The machines use the same energy, but the bill counts fewer kVAh.",
    );
  });
});
