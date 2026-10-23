import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { SchedulePlanDto } from "../api/types";
import { RoleProvider, type Role } from "../app/role";
import {
  jsonResponse,
  PLANT,
  recommendation,
  schedulePlan,
  SIM_LIVE_DAY_31_EVENING,
  stubApi,
} from "../test/fixtures";
import { MeltingPlanPage } from "./MeltingPlanPage";

const TIME_LIMIT =
  "This is the best plan found in 20 seconds. It meets every limit but may not be the cheapest " +
  "possible.";

function renderPlan(plan: SchedulePlanDto = schedulePlan(), role: Role = "supervisor") {
  const posts: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(
      stubApi(
        {
          "/api/sim": SIM_LIVE_DAY_31_EVENING,
          "/api/plant": PLANT,
          "/api/schedule/2026-02-05": plan,
        },
        {
          "/api/recommendations/50/decision": (init) => {
            posts.push(String(init?.body));
            return Promise.resolve(
              jsonResponse({ ...recommendation(50, "Follow the plan", 4670), status: "in_effect" }),
            );
          },
        },
      ),
    ),
  );
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <RoleProvider initialRole={role}>
        <MemoryRouter>
          <MeltingPlanPage />
        </MemoryRouter>
      </RoleProvider>
    </QueryClientProvider>,
  );
  return { posts };
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("MeltingPlanPage", () => {
  it("compares the usual pattern with the proposed plan", async () => {
    renderPlan();

    expect(
      await screen.findByRole("heading", { name: "Melting plan for Thursday 5 February" }),
    ).toBeInTheDocument();
    expect(
      await screen.findByRole("figure", { name: /^Usual pattern: 3 heats/ }),
    ).toBeInTheDocument();
    expect(screen.getByRole("figure", { name: /^Proposed plan: 3 heats/ })).toBeInTheDocument();
    const table = screen.getByRole("table", { name: "Usual pattern and proposed plan" });
    expect(within(table).getByRole("row", { name: /Energy cost/ })).toHaveTextContent(
      "Energy cost₹50,266₹45,595₹4,671 less",
    );
    expect(within(table).getByRole("row", { name: /Peak-hour share/ })).toHaveTextContent(
      "Peak-hour share27.7%4.0%",
    );
    expect(within(table).getByRole("row", { name: /Solar-hour share/ })).toHaveTextContent(
      "Solar-hour share35.0%62.0%",
    );
  });

  it("lists the smallest margin left on each limit", async () => {
    renderPlan();

    const limits = await screen.findByRole("table", { name: "Limits and smallest margins" });
    expect(within(limits).getByRole("row", { name: /Demand limit/ })).toHaveTextContent(
      "Demand limit1,187 kW164 kW left at 10:45",
    );
    expect(within(limits).getByRole("row", { name: /Crew in shift A/ })).toHaveTextContent(
      "Crew in shift A5 heats0 left",
    );
  });

  it("explains an impossible plan and offers no approval", async () => {
    const explanation =
      "No plan meets every limit. A plan would be possible without the demand limit.";
    renderPlan(schedulePlan({ status: "infeasible", heats: [], explanation }));

    expect(await screen.findByText(explanation)).toBeInTheDocument();
    expect(screen.getByText("The usual pattern stays in force.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^Approve plan/ })).toBeNull();
  });

  it("says when the solver stopped at its time limit", async () => {
    renderPlan(schedulePlan({ status: "feasible", explanation: TIME_LIMIT }));

    expect(await screen.findByText(TIME_LIMIT)).toBeInTheDocument();
  });

  it("approves the plan for its weekday", async () => {
    const user = userEvent.setup();
    const { posts } = renderPlan();

    await user.click(await screen.findByRole("button", { name: "Approve plan for Thursday" }));

    expect(posts).toEqual([JSON.stringify({ decision: "approve", name: "Supervisor" })]);
    expect(await screen.findByText("Plan approved for Thursday 5 February.")).toBeInTheDocument();
  });

  it("shows the owner the plan without the approval button", async () => {
    renderPlan(schedulePlan(), "owner");

    expect(await screen.findByText("Only the supervisor can approve changes.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^Approve plan/ })).toBeNull();
  });
});
