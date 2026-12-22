import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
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
  window.localStorage.clear();
});

function linkPaths(container: HTMLElement): (string | null)[] {
  return within(container)
    .getAllByRole("link")
    .map((link) => link.getAttribute("href"));
}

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

  it("lists Home, the supervisor's own screens, then the rest in See, Decide and Results", () => {
    renderShell();

    const navigation = screen.getByRole("navigation", { name: "Screens" });
    expect(linkPaths(navigation)).toEqual([
      "/",
      "/approvals",
      "/melting-plan",
      "/energy",
      "/overview",
      "/furnace",
      "/machines",
      "/upgrades",
      "/savings",
      "/alerts",
    ]);
    expect(
      within(navigation)
        .getAllByRole("heading")
        .map((heading) => heading.textContent),
    ).toEqual(["For you", "See", "Decide", "Results"]);
    expect(within(navigation).getByRole("link", { name: /^Energy/ })).toHaveAccessibleDescription(
      "Where the power goes",
    );
  });

  it("puts the owner's own screens first in the menu", () => {
    window.localStorage.setItem("urjanetra.role", "owner");
    renderShell();

    expect(linkPaths(screen.getByRole("navigation", { name: "Screens" }))).toEqual([
      "/",
      "/overview",
      "/savings",
      "/upgrades",
      "/energy",
      "/furnace",
      "/machines",
      "/approvals",
      "/melting-plan",
      "/alerts",
    ]);
  });

  it("gives each role its own phone tabs and puts the other screens under More", async () => {
    renderShell();
    const phone = screen.getByRole("navigation", { name: "Screens on a phone" });
    expect(linkPaths(phone)).toEqual(["/", "/approvals", "/melting-plan", "/energy"]);

    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Viewing as" }), "operator");
    expect(linkPaths(phone)).toEqual(["/", "/alerts", "/furnace", "/machines"]);

    await userEvent.click(within(phone).getByRole("button", { name: "More" }));
    expect(linkPaths(phone)).toEqual([
      "/overview",
      "/energy",
      "/approvals",
      "/melting-plan",
      "/upgrades",
      "/savings",
      "/",
      "/alerts",
      "/furnace",
      "/machines",
    ]);
  });

  it("closes the phone's More menu on Escape and on a tap elsewhere", async () => {
    const user = userEvent.setup();
    renderShell();
    const phone = screen.getByRole("navigation", { name: "Screens on a phone" });
    const more = within(phone).getByRole("button", { name: "More" });

    await user.click(more);
    await user.keyboard("{Escape}");
    expect(more).toHaveAttribute("aria-expanded", "false");

    await user.click(more);
    await user.click(screen.getByText("Simulated data."));
    expect(more).toHaveAttribute("aria-expanded", "false");
  });

  it("opens the demo controls from the day in the phone's top bar", async () => {
    const user = userEvent.setup();
    renderShell();

    await user.click(
      await screen.findByRole("button", { name: "Day 66, 14:35. Open the demo controls" }),
    );

    expect(screen.getByRole("dialog", { name: "Demo controls" })).toBeInTheDocument();
  });

  it("names the open page in the window's title", async () => {
    renderShell("/reports/savings");
    await waitFor(() => expect(document.title).toBe("Verified savings report | UrjaNetra"));
  });

  it("offers a way back from an address that does not exist", () => {
    renderShell("/no-such-page");

    expect(screen.getByRole("heading", { name: "Page not found" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Go to Home" })).toHaveAttribute("href", "/");
  });

  it("counts on More what waits on a screen that is not a tab", async () => {
    renderShell("/", {
      "/api/recommendations": [],
      "/api/alerts": [
        {
          id: 1,
          recipient_role: "supervisor",
          reply_kind: "approval",
          reply_code: null,
          sent_ts: SIM.now_ts - 600,
        },
      ],
    });

    const phone = screen.getByRole("navigation", { name: "Screens on a phone" });
    expect(
      await within(phone).findByRole("button", { name: "More, 1 waiting" }),
    ).toBeInTheDocument();
  });

  it("switches the menu between full details and icons only, and remembers the choice", async () => {
    window.localStorage.removeItem("urjanetra.railExpanded");
    vi.stubGlobal(
      "matchMedia",
      vi.fn(() => ({ matches: true, addEventListener: () => {}, removeEventListener: () => {} })),
    );
    renderShell();

    const navigation = screen.getByRole("navigation", { name: "Screens" });
    const toggle = within(navigation).getByRole("button", { name: "Show icons only" });
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(within(navigation).getByText("Where the power goes")).not.toHaveClass("sr-only");

    await userEvent.click(toggle);
    expect(within(navigation).getByRole("button", { name: "Show menu details" })).toHaveAttribute(
      "aria-expanded",
      "false",
    );
    expect(within(navigation).getByText("Where the power goes").closest(".sr-only")).not.toBeNull();
    expect(window.localStorage.getItem("urjanetra.railExpanded")).toBe("false");
  });

  it("keeps the menu clear of the demo dock at the bottom", () => {
    renderShell();
    expect(screen.getByRole("navigation", { name: "Screens" })).toHaveClass("pb-20");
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

  it("opens the role choices over the page from Choose where to start", async () => {
    const user = userEvent.setup();
    renderShell();

    await user.click(await screen.findByRole("button", { name: /Choose where to start/ }));
    const choices = screen.getByRole("dialog", { name: "Where would you like to start?" });
    expect(within(choices).getAllByRole("button", { name: /^I am/ })).toHaveLength(3);

    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).toBeNull();

    await user.click(screen.getByRole("button", { name: /Choose where to start/ }));
    await user.click(
      within(screen.getByRole("dialog")).getByRole("button", { name: /I am the supervisor/ }),
    );
    expect(screen.queryByRole("dialog")).toBeNull();
    const trail = await screen.findByRole("navigation", { name: "Breadcrumb" });
    expect(within(trail).getByText("Approvals")).toHaveAttribute("aria-current", "page");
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
    expect(await screen.findByText("A printable month of verified savings.")).toBeInTheDocument();
  });

  it("counts the decisions waiting on the Approvals menu item", async () => {
    renderShell("/", { "/api/recommendations": [{ id: 1 }, { id: 2 }], "/api/alerts": [] });

    const navigation = screen.getByRole("navigation", { name: "Screens" });
    expect(
      await within(navigation).findByRole("link", { name: /^Approvals.*2 waiting/ }),
    ).toBeInTheDocument();
  });

  it("counts waiting decisions only for the supervisor, who makes them", async () => {
    renderShell("/", { "/api/recommendations": [{ id: 1 }, { id: 2 }], "/api/alerts": [] });
    const navigation = screen.getByRole("navigation", { name: "Screens" });
    await within(navigation).findByRole("link", { name: /^Approvals.*2 waiting/ });

    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Viewing as" }), "owner");

    expect(within(navigation).getByRole("link", { name: /^Approvals/ })).not.toHaveAccessibleName(
      /\d+ waiting/,
    );
  });

  it("counts on Alerts only the messages that wait for the viewer's own reply", async () => {
    const forSupervisor = {
      id: 1,
      recipient_role: "supervisor",
      reply_kind: "approval",
      reply_code: null,
      sent_ts: SIM.now_ts - 600,
    };
    renderShell("/", { "/api/recommendations": [], "/api/alerts": [forSupervisor] });
    const navigation = screen.getByRole("navigation", { name: "Screens" });
    await within(navigation).findByRole("link", { name: /^Alerts.*1 waiting for a reply/ });

    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Viewing as" }), "operator");

    expect(within(navigation).getByRole("link", { name: /^Alerts/ })).not.toHaveAccessibleName(
      /waiting for a reply/,
    );
  });

  it("always shows the simulated-data notice", () => {
    renderShell();

    const notice = screen.getByRole("note");
    expect(notice.textContent).toMatch(/^Simulated data\./);
    expect(within(notice).queryByRole("button", { name: /close|dismiss/i })).toBeNull();
  });

  it("shows the plant and the simulated time", async () => {
    window.localStorage.setItem("urjanetra.railExpanded", "true");
    renderShell();

    expect(screen.getAllByText("UrjaNetra").length).toBeGreaterThan(0);
    expect(await screen.findByText("Demo Foundry A")).toBeInTheDocument();
    expect(await screen.findByText("Day 66 of 112, Wednesday 11 March, 14:35")).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "Viewing as" })).toHaveValue("supervisor");
  });
});
