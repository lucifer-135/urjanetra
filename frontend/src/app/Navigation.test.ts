import { describe, expect, it } from "vitest";
import { awaitsReply } from "../lib/alerts";
import { pageGuide } from "./Navigation";

const NOW = 1_000_000;
const HOUR = 3600;

describe("awaitsReply", () => {
  it("counts an unanswered alert that asks for a reply, from the last day only", () => {
    const ask = { reply_kind: "approval" as const, reply_code: null, sent_ts: NOW - 2 * HOUR };
    expect(awaitsReply(ask, NOW)).toBe(true);
    expect(awaitsReply({ ...ask, sent_ts: NOW - 30 * HOUR }, NOW)).toBe(false);
    expect(awaitsReply({ ...ask, reply_code: "1" }, NOW)).toBe(false);
    expect(awaitsReply({ ...ask, reply_kind: "none" as const }, NOW)).toBe(false);
  });
});

describe("pageGuide", () => {
  it("traces a screen and a report back to Home", () => {
    expect(pageGuide("/energy")?.crumbs.map((crumb) => crumb.label)).toEqual(["Home", "Energy"]);
    expect(pageGuide("/reports/carbon")?.crumbs.map((crumb) => crumb.path)).toEqual([
      "/",
      "/savings",
      "/reports/carbon",
    ]);
  });

  it("has no trail on Home or an unknown page", () => {
    expect(pageGuide("/")).toBeNull();
    expect(pageGuide("/nowhere")).toBeNull();
  });
});
