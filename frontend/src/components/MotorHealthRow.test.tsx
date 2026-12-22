import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { machine } from "../test/fixtures";
import { MotorHealthRow } from "./MotorHealthRow";

describe("MotorHealthRow", () => {
  it("says the motor's normal behaviour is still being learned", () => {
    render(<MotorHealthRow machine={machine("learning")} day={12} />);

    expect(
      screen.getByText("Learning this motor's normal behaviour (day 12 of 28)."),
    ).toBeInTheDocument();
  });

  it("shows the score with its word and the days to the alarm level", () => {
    render(<MotorHealthRow machine={machine("warning")} day={66} />);

    expect(screen.getByRole("meter", { name: "Health score" })).toHaveAttribute(
      "aria-valuenow",
      "48",
    );
    expect(screen.getByText("Warning, health score 48 of 100")).toBeInTheDocument();
    expect(screen.getByText("About 9 days to the alarm level")).toBeInTheDocument();
  });

  it("says when vibration is not rising", () => {
    render(<MotorHealthRow machine={machine("healthy")} day={66} />);

    expect(screen.getByText("Healthy, health score 92 of 100")).toBeInTheDocument();
    expect(screen.getByText("Vibration is not rising")).toBeInTheDocument();
  });

  it("does not count down to an alarm months away", () => {
    render(<MotorHealthRow machine={machine("healthy", { days_to_alarm: 670 })} day={66} />);

    expect(screen.getByText("No alarm expected in the next 90 days")).toBeInTheDocument();
  });
});
