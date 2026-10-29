import { act, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Reveal } from "./Reveal";

function placeAt(top: number) {
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue({
    top,
  } as DOMRect);
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe("Reveal", () => {
  it("stays hidden below the fold, then shows once scrolled to, even by a jump", () => {
    placeAt(5000);
    render(
      <Reveal>
        <p>Step 1</p>
      </Reveal>,
    );
    const wrapper = screen.getByText("Step 1").parentElement;
    expect(wrapper).toHaveClass("opacity-0");

    // A jump past the section: its top is now far above the window.
    placeAt(-2000);
    vi.spyOn(window, "requestAnimationFrame").mockImplementation((callback) => {
      callback(0);
      return 1;
    });
    act(() => {
      window.dispatchEvent(new Event("scroll"));
    });
    expect(wrapper).toHaveClass("opacity-100");
  });

  it("always shows in print", () => {
    placeAt(5000);
    render(
      <Reveal>
        <p>Step 2</p>
      </Reveal>,
    );
    expect(screen.getByText("Step 2").parentElement).toHaveClass("print:opacity-100");
  });
});
