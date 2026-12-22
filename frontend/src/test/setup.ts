import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

// jsdom does not scroll; the app returns to the top of each newly opened screen.
window.scrollTo = () => {};

// Vitest runs without globals, so Testing Library cannot register its own cleanup.
afterEach(() => {
  cleanup();
  // The dashboard remembers choices such as the role, which must not carry into the next test.
  window.localStorage.clear();
});
