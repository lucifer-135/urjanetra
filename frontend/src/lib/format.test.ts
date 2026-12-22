import { describe, expect, it } from "vitest";
import {
  formatInr,
  formatInrCompact,
  formatKw,
  formatKwh,
  formatNumber,
  formatPct,
  formatPlantDate,
  formatPlantTime,
  formatSec,
  formatSimClock,
  formatSimDay,
  formatSimTime,
} from "./format";

// 11 March 2026, 09:05 UTC, which is 14:35 in the plant (India Standard Time).
const MARCH_11_0905_UTC = Date.UTC(2026, 2, 11, 9, 5) / 1000;

describe("format", () => {
  it("groups rupees the Indian way", () => {
    expect(formatInr(340000)).toBe("₹3,40,000");
    expect(formatInr(-1250.4)).toBe("-₹1,250");
  });

  it("shortens large rupee amounts to lakh and crore", () => {
    expect(formatInrCompact(480000)).toBe("₹4.8 lakh");
    expect(formatInrCompact(4_500_000_000)).toBe("₹450 crore");
    expect(formatInrCompact(72000)).toBe("₹72,000");
  });

  it("formats energy with a space before the unit", () => {
    expect(formatKwh(66996.05)).toBe("66,996 kWh");
  });

  it("says when there was no production", () => {
    expect(formatSec(null)).toBe("No production");
    expect(formatSec(836.4)).toBe("836 kWh/t");
  });

  it("formats fractions as percentages with one decimal", () => {
    expect(formatPct(0.098)).toBe("9.8%");
    expect(formatPct(0.1)).toBe("10.0%");
  });

  it("shows plant time and date", () => {
    expect(formatPlantTime(MARCH_11_0905_UTC)).toBe("14:35");
    expect(formatPlantDate(MARCH_11_0905_UTC)).toBe("Wednesday 11 March");
  });

  it("names the simulated day", () => {
    expect(formatSimDay(66, 112)).toBe("Day 66 of 112");
  });

  it("writes the clock line, with a day's end as 24:00 on that day", () => {
    const april27Midnight = Date.UTC(2026, 3, 26, 18, 30) / 1000;

    expect(formatSimClock(66, 112, "2026-03-11", MARCH_11_0905_UTC)).toBe(
      "Day 66 of 112, Wednesday 11 March, 14:35",
    );
    expect(formatSimClock(112, 112, "2026-04-26", april27Midnight)).toBe(
      "Day 112 of 112, Sunday 26 April, 24:00",
    );
    expect(formatSimTime("2026-04-26", april27Midnight)).toBe("24:00");
  });
});

describe("formatKw", () => {
  it("groups thousands, like every other number", () => {
    expect(formatKw(1187)).toBe("1,187 kW");
    expect(formatKw(973.4)).toBe("973 kW");
  });
});

describe("formatNumber", () => {
  it("rounds and groups a number that has its unit somewhere else", () => {
    expect(formatNumber(1003.6)).toBe("1,004");
    expect(formatNumber(820)).toBe("820");
  });
});
