import { describe, expect, it } from "vitest";
import type { MachineHealthDto, MotorHealthDayDto } from "../api/types";
import { machineHealthSummary } from "./machines";

function motor(name: string, state: MotorHealthDayDto["state"] | null): MachineHealthDto {
  return {
    motor_id: name,
    name,
    channel: "C",
    warn_mm_s: 2.8,
    alarm_mm_s: 4.5,
    latest:
      state === null
        ? null
        : { date: "2026-03-11", score: 80, state, days_to_alarm: null, vib_median_mm_s: 1.5 },
    history: [],
  };
}

describe("machineHealthSummary", () => {
  it("names the motors that need attention, worst first", () => {
    expect(
      machineHealthSummary([
        motor("Compressor motor", "healthy"),
        motor("Sand mixer motor", "warning"),
        motor("Cooling pump motor", "alarm"),
      ]),
    ).toEqual({
      attention: 2,
      text: "2 of 3 motors need attention: Cooling pump motor (Alarm), Sand mixer motor (Warning).",
    });
  });

  it("says all motors are healthy, counting Watch as healthy with a note", () => {
    expect(
      machineHealthSummary([motor("A", "healthy"), motor("B", "watch"), motor("C", "healthy")]),
    ).toEqual({ attention: 0, text: "All 3 motors are healthy. 1 is on watch." });
    expect(machineHealthSummary([motor("A", "healthy"), motor("B", "healthy")]).text).toBe(
      "All 2 motors are healthy.",
    );
  });

  it("says the models are still learning before any motor is assessed", () => {
    expect(machineHealthSummary([motor("A", "learning"), motor("B", null)])).toEqual({
      attention: 0,
      text: "Still learning each motor's normal behaviour.",
    });
  });
});
