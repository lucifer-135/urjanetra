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

function renderShell(path = "/", extra: Record<string, unknown> = {}) {
  vi.stubGlobal(
    "fetch",
    vi.fn((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.startsWith("/api/sim")) return Promise.resolve(respond(SIM));
      if (url.startsWith("/api/plant")) return Promise.resolve(respond(PLANT));
      const route = Object.keys(extra).find((prefix) => url.startsWith(prefix));
      if (route !== undefined) return Promise.resolve(respond(extra[route]));
      return Promise.resolve(respond({ message: "Not found." }, 404));
    }),
  );
  const router = createMemoryRouter(appRoutes, { initialEntries: [path] });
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

  it("lists Home, then the screens in their See, Decide and Results groups, with hints", () => {
    renderShell();

    const navigation = screen.getByRole("navigation", { name: "Screens" });
    const names = within(navigation)
      .getAllByRole("link")
      .map((link) => link.getAttribute("href"));
    expect(names).toEqual([
      "/",
      "/",
      "/overview",
      "/energy",
      "/furnace",
      "/machines",
      "/approvals",
      "/melting-plan",
      "/savings",
      "/alerts",
    ]);
    expect(
      within(navigation)
        .getAllByRole("heading")
        .map((heading) => heading.textContent),
    ).toEqual(["See", "Decide", "Results"]);
    expect(within(navigation).getByRole("link", { name: /^Energy/ })).toHaveAccessibleDescription(
      "Where the plant's power goes, machine by machine.",
    );
  });

  it("opens on Home, which offers a start for each role", async () => {
    renderShell();

    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: "Use less energy per tonne, and prove it.",
      }),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /I am the owner/ })).toBeInTheDocument();
    expect(screen.queryByRole("navigation", { name: "Breadcrumb" })).toBeNull();
  });

  it("shows where a page sits and what it is for", async () => {
    renderShell("/reports/savings");

    const trail = screen.getByRole("navigation", { name: "Breadcrumb" });
    expect(
      within(trail)
        .getAllByRole("link")
        .map((link) => link.textContent),
    ).toEqual(["Home", "Savings"]);
    expect(within(trail).getByText("Verified savings report")).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(screen.getByText("A printable month of verified savings.")).toBeInTheDocument();
  });

  it("counts the decisions waiting on the Approvals menu item", async () => {
    renderShell("/", { "/api/recommendations": [{ id: 1 }, { id: 2 }], "/api/alerts": [] });

    const navigation = screen.getByRole("navigation", { name: "Screens" });
    expect(
      await within(navigation).findByRole("link", { name: /^Approvals.*2 waiting/ }),
    ).toBeInTheDocument();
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
