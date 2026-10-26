import { describe, expect, it } from "vitest";
import { monthBounds, monthName, storyMonths } from "./reports";

describe("report months", () => {
  it("lists the story's months up to the simulated day", () => {
    expect(storyMonths("2026-03-11")).toEqual(["2026-01", "2026-02", "2026-03"]);
  });

  it("gives a month's first and last dates", () => {
    expect(monthBounds("2026-02")).toEqual({ from: "2026-02-01", to: "2026-02-28" });
    expect(monthBounds("2026-04")).toEqual({ from: "2026-04-01", to: "2026-04-30" });
  });

  it("names a month in plain English", () => {
    expect(monthName("2026-03")).toBe("March 2026");
  });
});
