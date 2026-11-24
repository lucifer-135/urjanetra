import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { stripSummary, tariffSegments } from "../lib/dayStrip";
import { DAY_START, NOW, PLANT_SEGMENTS, STRIP_HEATS } from "../test/fixtures";
import { DayStrip } from "./DayStrip";

const SEGMENTS = tariffSegments(PLANT_SEGMENTS);

function prefersReducedMotion(reduce: boolean) {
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

function renderStrip(animate: boolean) {
  return render(
    <DayStrip
      heats={STRIP_HEATS}
      segments={SEGMENTS}
      dayStartTs={DAY_START}
      nowTs={NOW}
      animate={animate}
    />,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("DayStrip", () => {
  it("explains the furnace lanes and the heat labels in words", () => {
    prefersReducedMotion(false);
    renderStrip(false);

    expect(screen.getByText(/F1 and F2 are the two induction furnaces\./)).toBeInTheDocument();
  });

  it("is named by its text summary", () => {
    prefersReducedMotion(false);
    renderStrip(false);

    const summary = stripSummary(STRIP_HEATS, SEGMENTS, NOW, DAY_START);
    expect(screen.getByRole("figure", { name: summary })).toBeInTheDocument();
  });

  it("draws planned heats with a dashed outline", () => {
    prefersReducedMotion(false);
    const { container } = renderStrip(false);

    const planned = container.querySelectorAll('[data-planned="true"]');
    const done = container.querySelectorAll('[data-planned="false"]');
    expect(planned).toHaveLength(4);
    expect(done).toHaveLength(7);
    planned.forEach((block) => expect(block).toHaveClass("border-dashed"));
    done.forEach((block) => expect(block).not.toHaveClass("border-dashed"));
  });

  it("fills from midnight to now when asked to", () => {
    prefersReducedMotion(false);
    const { container } = renderStrip(true);

    expect(container.querySelector(".day-strip-fill")).not.toBeNull();
  });

  it("does not animate when the viewer prefers reduced motion", () => {
    prefersReducedMotion(true);
    const { container } = renderStrip(true);

    expect(container.querySelector(".day-strip-fill")).toBeNull();
  });

  it("shows the now line at the simulated time", () => {
    prefersReducedMotion(false);
    renderStrip(false);

    expect(screen.getByText("Now 14:35")).toBeInTheDocument();
  });
});
