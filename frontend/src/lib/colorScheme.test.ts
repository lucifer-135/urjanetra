import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useColorScheme } from "./colorScheme";

type Listener = () => void;

/** A stand-in for the browser's dark-mode media query that the test can flip. */
function stubDarkQuery(initiallyDark: boolean) {
  const listeners = new Set<Listener>();
  const query = {
    matches: initiallyDark,
    addEventListener: (_type: string, listener: Listener) => listeners.add(listener),
    removeEventListener: (_type: string, listener: Listener) => listeners.delete(listener),
  };
  vi.stubGlobal(
    "matchMedia",
    vi.fn(() => query),
  );
  return {
    setDark(dark: boolean) {
      query.matches = dark;
      listeners.forEach((listener) => listener());
    },
  };
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("useColorScheme", () => {
  it("follows the viewer's colour scheme and its changes", () => {
    const darkQuery = stubDarkQuery(false);
    const { result } = renderHook(() => useColorScheme());
    expect(result.current).toBe("light");

    act(() => darkQuery.setDark(true));
    expect(result.current).toBe("dark");
  });

  it("is light where the browser cannot report a scheme", () => {
    vi.stubGlobal("matchMedia", undefined);
    const { result } = renderHook(() => useColorScheme());
    expect(result.current).toBe("light");
  });
});
