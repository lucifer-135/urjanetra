import { useSyncExternalStore } from "react";

export type ColorScheme = "light" | "dark";

// The same query that switches the CSS tokens in styles/tokens.css.
const DARK = "(prefers-color-scheme: dark)";

function subscribe(onChange: () => void): () => void {
  if (typeof window.matchMedia !== "function") return () => {};
  const query = window.matchMedia(DARK);
  query.addEventListener("change", onChange);
  return () => query.removeEventListener("change", onChange);
}

function currentScheme(): ColorScheme {
  return typeof window.matchMedia === "function" && window.matchMedia(DARK).matches
    ? "dark"
    : "light";
}

/** The viewer's colour scheme, for the canvas charts that cannot read the CSS tokens. */
export function useColorScheme(): ColorScheme {
  return useSyncExternalStore(subscribe, currentScheme, () => "light");
}
