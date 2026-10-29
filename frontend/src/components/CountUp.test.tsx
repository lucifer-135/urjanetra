import { act, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { CountUp } from "./CountUp";

const format = (value: number) => `₹${Math.round(value)}`;

function stubFrames() {
  let now = 0;
  const pending: FrameRequestCallback[] = [];
  vi.spyOn(window, "requestAnimationFrame").mockImplementation((callback) => {
    pending.push(callback);
    return pending.length;
  });
  vi.spyOn(window, "cancelAnimationFrame").mockImplementation(() => {});
  return (ms: number) =>
    act(() => {
      now += ms;
      pending.splice(0).forEach((callback) => callback(now));
    });
}

function stubReducedMotion(reduced: boolean) {
  vi.stubGlobal(
    "matchMedia",
    vi.fn(() => ({ matches: reduced, addEventListener: () => {}, removeEventListener: () => {} })),
  );
}

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("CountUp", () => {
  it("counts up from zero to the value, while screen readers get the value at once", () => {
    stubReducedMotion(false);
    const tick = stubFrames();
    render(<CountUp value={1000} format={format} />);

    expect(screen.getByText("₹1000", { selector: ".sr-only" })).toBeInTheDocument();
    tick(0);
    tick(350);
    const shown = Number(screen.getByTestId("count-up").textContent?.slice(1));
    expect(shown).toBeGreaterThan(0);
    expect(shown).toBeLessThan(1000);
    tick(1000);
    expect(screen.getByTestId("count-up")).toHaveTextContent("₹1000");
  });

  it("shows the value straight away for viewers who ask for less motion", () => {
    stubReducedMotion(true);
    render(<CountUp value={1000} format={format} />);
    expect(screen.getByTestId("count-up")).toHaveTextContent("₹1000");
  });

  it("flashes when the value changes after it first appears", () => {
    stubReducedMotion(true);
    const { rerender } = render(<CountUp value={1000} format={format} />);
    expect(screen.getByTestId("count-up")).not.toHaveClass("motion-safe:animate-value-flash");

    rerender(<CountUp value={1200} format={format} />);
    expect(screen.getByTestId("count-up")).toHaveClass("motion-safe:animate-value-flash");
  });
});
