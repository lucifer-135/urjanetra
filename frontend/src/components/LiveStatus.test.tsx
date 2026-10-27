import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { LiveStatus } from "./LiveStatus";

describe("LiveStatus", () => {
  it("says the data is live and pulses its dot in Live mode", () => {
    render(<LiveStatus state="live" />);
    expect(screen.getByRole("status")).toHaveTextContent("Live data");
    expect(screen.getByTestId("live-dot")).toHaveClass("motion-safe:animate-live-pulse");
  });

  it("says the story is a replay, with a still dot", () => {
    render(<LiveStatus state="story" />);
    expect(screen.getByRole("status")).toHaveTextContent("Story replay");
    expect(screen.getByTestId("live-dot")).not.toHaveClass("motion-safe:animate-live-pulse");
  });

  it("has a one-word form for phones", () => {
    render(<LiveStatus state="story" />);
    expect(screen.getByText("Replay")).toHaveClass("sm:hidden");
    expect(screen.getByText("Story replay")).toHaveClass("hidden", "sm:inline");
  });

  it("says when the server cannot be reached", () => {
    render(<LiveStatus state="offline" />);
    expect(screen.getByRole("status")).toHaveTextContent("Server unreachable");
  });
});
