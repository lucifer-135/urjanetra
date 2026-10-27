import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { PanelSkeleton, Skeleton } from "./Skeleton";

describe("Skeleton", () => {
  it("is a shimmering block that screen readers skip", () => {
    const { container } = render(<Skeleton className="h-9 w-80" />);
    const block = container.firstElementChild;
    expect(block).toHaveClass("shimmer", "h-9", "w-80");
    expect(block).toHaveAttribute("aria-hidden", "true");
  });
});

describe("PanelSkeleton", () => {
  it("announces what is loading once, with the shape of a chart panel inside", () => {
    const { container } = render(<PanelSkeleton label="Loading the energy chart" />);
    expect(screen.getByLabelText("Loading the energy chart")).toHaveAttribute("aria-busy", "true");
    // A title, two summary lines and the chart area.
    expect(container.querySelectorAll(".shimmer")).toHaveLength(4);
  });
});
