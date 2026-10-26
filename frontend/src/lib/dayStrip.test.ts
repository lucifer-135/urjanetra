import { describe, expect, it } from "vitest";
import { DAY_START, heat, NOW, PLANT_SEGMENTS, planned, STRIP_HEATS } from "../test/fixtures";
import {
  doneHeat,
  heatBlocks,
  heatsOnDay,
  plannedHeat,
  stripHeats,
  stripSummary,
  tariffSegments,
} from "./dayStrip";

describe("tariffSegments", () => {
  it("keeps the day's six segments in order, labelled with their price", () => {
    const segments = tariffSegments([...PLANT_SEGMENTS].reverse());

    expect(segments.map(({ slot, startMin, endMin }) => [slot, startMin, endMin])).toEqual([
      ["normal", 0, 360],
      ["peak", 360, 540],
      ["solar", 540, 1020],
      ["normal", 1020, 1080],
      ["peak", 1080, 1320],
      ["normal", 1320, 1440],
    ]);
    expect(segments[2].label).toBe("Solar, ₹6.00 per kWh");
  });
});

describe("heatBlocks", () => {
  it("places a heat by its melting and holding minutes", () => {
    const [block] = heatBlocks([doneHeat(heat(3, "F1", 570, 52, 15))], DAY_START);

    expect(block).toMatchObject({
      lane: 0,
      x0Min: 570,
      meltEndMin: 622,
      x1Min: 637,
      planned: false,
      label: "H3",
    });
  });

  it("puts each furnace in its own lane and marks planned heats", () => {
    const blocks = heatBlocks([plannedHeat(planned(11, "F2", 1140))], DAY_START);

    expect(blocks[0]).toMatchObject({ lane: 1, x0Min: 1140, meltEndMin: 1200, x1Min: 1215 });
    expect(blocks[0].planned).toBe(true);
  });

  it("cuts a heat that crosses midnight at the edge of the day", () => {
    const fromYesterday = doneHeat(heat(11, "F1", -20, 50, 20));
    const intoTomorrow = doneHeat(heat(12, "F2", 1420, 50, 20));

    const [early, late] = heatBlocks([fromYesterday, intoTomorrow], DAY_START);

    expect(early).toMatchObject({ x0Min: 0, meltEndMin: 30, x1Min: 50 });
    expect(late).toMatchObject({ x0Min: 1420, meltEndMin: 1440, x1Min: 1440 });
  });
});

describe("heatsOnDay", () => {
  it("keeps the heats that ran during the day, including those across midnight", () => {
    const heats = [
      heat(1, "F1", -200),
      heat(2, "F1", -20, 50, 20),
      heat(3, "F2", 600),
      heat(4, "F2", 1420, 50, 20),
      heat(5, "F1", 1450),
    ];

    expect(heatsOnDay(heats, DAY_START).map((h) => h.id)).toEqual([
      "D066-H02",
      "D066-H03",
      "D066-H04",
    ]);
  });
});

describe("stripSummary", () => {
  it("counts the heats done by tariff hours and the heats planned", () => {
    expect(stripSummary(STRIP_HEATS, tariffSegments(PLANT_SEGMENTS), NOW, DAY_START)).toBe(
      "Today: 7 heats done (2 in peak hours, 4 in solar hours, 1 in normal hours). " +
        "4 heats planned.",
    );
  });

  it("says when there are no heats yet", () => {
    expect(stripSummary([], tariffSegments(PLANT_SEGMENTS), NOW, DAY_START)).toBe(
      "Today: no heats yet.",
    );
  });

  it("counts a heat across midnight once, on the day its melting is at its middle", () => {
    // Melting from 23:40 to 00:30 is at its middle at 00:05, so it counts on the next day.
    const heats = [doneHeat(heat(1, "F1", -20, 50, 20)), doneHeat(heat(2, "F2", 1420, 50, 20))];

    expect(stripSummary(heats, tariffSegments(PLANT_SEGMENTS), NOW, DAY_START)).toBe(
      "Today: 1 heat done (1 in normal hours).",
    );
  });
});

describe("stripHeats", () => {
  it("adds the plan's heats that have not run yet", () => {
    const done = [heat(1, "F1", 600), heat(2, "F2", 660)];
    const plan = [
      planned(1, "F1", 600), // done already
      planned(2, "F2", 675), // done, started 15 minutes later than planned
      planned(3, "F1", 870), // running at 14:35, not tapped yet
      planned(4, "F2", 930),
    ];

    const heats = stripHeats(done, plan, NOW);

    expect(heats.map((h) => [h.label, h.planned])).toEqual([
      ["H1", false],
      ["H2", false],
      ["H3", true],
      ["H4", true],
    ]);
  });
});
