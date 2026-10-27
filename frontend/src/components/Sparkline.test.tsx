import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Sparkline } from "./Sparkline";

describe("Sparkline", () => {
  it("is decoration only: the sentence beside it carries the values", () => {
    const { container } = render(<Sparkline points={[1, 2, 3]} />);
    expect(container.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
  });

  it("breaks the line at a day that is not counted, and marks a lone day with a dot", () => {
    const { container } = render(<Sparkline points={[1000, null, 1200, 900]} />);
    expect(container.querySelectorAll("polyline")).toHaveLength(1);
    // The lone day before the gap, and the latest day, which is always marked.
    expect(container.querySelectorAll("circle")).toHaveLength(2);
  });

  it("draws nothing without points", () => {
    const { container } = render(<Sparkline points={[]} />);
    expect(container.querySelector("svg")).toBeNull();
  });
});
