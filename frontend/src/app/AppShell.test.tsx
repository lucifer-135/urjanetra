import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { PlantDto, SimStatusDto } from "../api/types";
import { RoleProvider } from "./role";
import { appRoutes } from "./routes";

// Day 66, 14:35 plant time.
const SIM: SimStatusDto = {
  mode: "story",
  now_ts: Date.UTC(2026, 2, 11, 9, 5) / 1000,
  day: 66,
  week: 10,
  phase: "improving",
  date: "2026-03-11",
  total_days: 112,
  landing_day: 66,
  chapters: [],
};

const PLANT: PlantDto = {
  name: "Demo Foundry A",
  timezone: "Asia/Kolkata",
  demand_limit_kw: 1187,
  channels: [],
  motors: [],
  tariff_segments: [],
  shifts: [],
  breaks: [],
};

function respond(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function renderShell() {
  vi.stubGlobal(
    "fetch",
    vi.fn((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.startsWith("/api/sim")) return Promise.resolve(respond(SIM));
      if (url.startsWith("/api/plant")) return Promise.resolve(respond(PLANT));
      return Promise.resolve(respond({ message: "Not found." }, 404));
    }),
  );
  const router = createMemoryRouter(appRoutes, { initialEntries: ["/"] });
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <RoleProvider>
        <RouterProvider router={router} />
      </RoleProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

// An element that the print: variant hides, or one inside it.
const PRINT_HIDDEN = '[class~="print:hidden"]';

describe("AppShell", () => {
  it("leaves the navigation and the demo dock out of print, but not the simulated notice", async () => {
    renderShell();

    expect(screen.getByRole("navigation", { name: "Screens" })).toHaveClass("print:hidden");
    expect(screen.getByRole("navigation", { name: "Screens on a phone" })).toHaveClass(
      "print:hidden",
    );
    const dock = await screen.findByRole("region", { name: "Demo controls" });
    expect(dock.closest(PRINT_HIDDEN)).not.toBeNull();
    expect(screen.getByText("Simulated data.").closest(PRINT_HIDDEN)).toBeNull();
  });

  it("lists the screens in order", () => {
    renderShell();

    const navigation = screen.getByRole("navigation", { name: "Screens" });
    const names = within(navigation)
      .getAllByRole("link")
      .map((link) => link.textContent?.trim());
    expect(names).toEqual([
      "Overview",
      "Energy",
      "Furnace",
      "Approvals",
      "Melting plan",
      "Machines",
      "Savings",
      "Alerts",
    ]);
  });

  it("always shows the simulated-data notice", () => {
    renderShell();

    const notice = screen.getByRole("note");
    expect(notice.textContent).toMatch(/^Simulated data\./);
    expect(within(notice).queryByRole("button", { name: /close|dismiss/i })).toBeNull();
  });

  it("shows the plant and the simulated time", async () => {
    renderShell();

    expect(screen.getAllByText("UrjaNetra").length).toBeGreaterThan(0);
    expect(await screen.findByText("Demo Foundry A")).toBeInTheDocument();
    expect(await screen.findByText("Day 66 of 112, Wednesday 11 March, 14:35")).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "Viewing as" })).toHaveValue("supervisor");
  });
});
