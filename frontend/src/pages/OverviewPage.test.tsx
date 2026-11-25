import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { SERVER_UNREACHABLE } from "../api/client";
import { RoleProvider, SUPERVISOR_DECIDES, type Role } from "../app/role";
import {
  MV_DAY,
  MV_SUMMARY,
  PLANT,
  recommendation,
  SIM_DAY_66,
  stubApi,
  WEEK_KPIS,
} from "../test/fixtures";
import { OverviewPage } from "./OverviewPage";

const WAITING = [
  recommendation(1, "Repair the cooling-water pump", 900),
  recommendation(2, "Replace the sand mixer bearing", 0),
  recommendation(3, "Set a holding-time target of 15 minutes", 3300),
  recommendation(4, "Switch off the lights in daylight", 1200),
];

function api(waiting = WAITING) {
  return stubApi({
    "/api/sim": SIM_DAY_66,
    "/api/plant": PLANT,
    "/api/kpis/summary": WEEK_KPIS,
    "/api/mv/days": [MV_DAY],
    "/api/mv/summary": MV_SUMMARY,
    "/api/recommendations": waiting,
    "/api/heats": [],
    "/api/machines": [],
  });
}

function renderOverview(fetchImpl: typeof fetch, role: Role = "supervisor") {
  vi.stubGlobal("fetch", vi.fn(fetchImpl));
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <RoleProvider initialRole={role}>
        <MemoryRouter>
          <OverviewPage />
        </MemoryRouter>
      </RoleProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("OverviewPage", () => {
  it("shows placeholders while it loads", () => {
    renderOverview(() => new Promise<Response>(() => {}));

    expect(screen.getByLabelText("Loading the overview")).toHaveAttribute("aria-busy", "true");
  });

  it("says when no decisions are waiting", async () => {
    renderOverview(api([]));

    expect(
      await screen.findByText(
        "No decisions are waiting. New recommendations appear after each shift.",
      ),
    ).toBeInTheDocument();
  });

  it("explains a server that cannot be reached", async () => {
    renderOverview(() => Promise.reject(new TypeError("Failed to fetch")));

    expect(await screen.findByText(SERVER_UNREACHABLE)).toBeInTheDocument();
  });

  it("states the week and the verified saving", async () => {
    renderOverview(api());

    expect(
      await screen.findByText(/^This week the plant used 836 kWh per tonne of liquid metal/),
    ).toBeInTheDocument();
    expect(screen.getByText("₹3,40,000")).toBeInTheDocument();
    expect(screen.getByText("Guardrails: Holds")).toBeInTheDocument();
    const words = screen.getByRole("group", { name: "What these words mean" });
    expect(
      within(words)
        .getAllByRole("button")
        .map((term) => term.textContent),
    ).toEqual(["kWh per tonne", "adjusted baseline", "guardrails"]);
    // MV_DAY saves ₹7,500 on energy and ₹3,000 on the tariff.
    expect(screen.getByText("₹10,500 on the last verified day.")).toBeInTheDocument();
  });

  it("lays the week out as tiles that open their screens", async () => {
    renderOverview(api());

    expect(
      await screen.findByRole("link", { name: "Verified saving so far: open Savings" }),
    ).toHaveAttribute("href", "/savings");
    expect(
      screen.getByRole("link", { name: "Energy per tonne this week: open Energy" }),
    ).toHaveAttribute("href", "/energy");
    expect(
      await screen.findByText("Still learning each motor's normal behaviour."),
    ).toBeInTheDocument();
  });

  it("lists the three most valuable decisions for the supervisor to review", async () => {
    renderOverview(api());

    const list = await screen.findByRole("list", { name: "Waiting for your decision" });
    const items = within(list).getAllByRole("listitem");
    expect(items.map((item) => within(item).getByRole("heading").textContent)).toEqual([
      "Set a holding-time target of 15 minutes",
      "Switch off the lights in daylight",
      "Repair the cooling-water pump",
    ]);
    expect(within(items[0]).getByRole("link", { name: "Review" })).toHaveAttribute(
      "href",
      "/approvals?id=3",
    );
    expect(screen.getByRole("link", { name: "See all 4 waiting decisions" })).toBeInTheDocument();
  });

  it("shows the owner the decisions without buttons", async () => {
    renderOverview(api(), "owner");

    const list = await screen.findByRole("list", { name: "Waiting for a decision" });
    expect(within(list).queryByRole("link", { name: "Review" })).toBeNull();
    expect(screen.getByText(SUPERVISOR_DECIDES)).toBeInTheDocument();
  });
});
