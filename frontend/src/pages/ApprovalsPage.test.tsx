import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { PlantDto, RecommendationDetailDto, SimStatusDto } from "../api/types";
import { RoleProvider, SUPERVISOR_DECIDES, type Role } from "../app/role";
import {
  jsonResponse,
  PLANT,
  recommendation,
  recommendationDetail,
  SIM_DAY_66,
  SIM_LIVE_DAY_29,
  stubApi,
} from "../test/fixtures";
import { ApprovalsPage } from "./ApprovalsPage";

const HOLDING = recommendation(3, "Set a furnace holding-time target", 3300);
const LEAKS = recommendation(9, "Repair compressed-air leaks", 1900);
const PLANT_WITH_SAND_MIXER: PlantDto = {
  ...PLANT,
  channels: [{ code: "SAND", name: "Sand plant", group: "auxiliary", derived: false }],
  motors: [
    { id: "M-SAND", channel: "SAND", name: "Sand mixer motor", warn_mm_s: 4.5, alarm_mm_s: 7.1 },
  ],
};

type Answer = () => Promise<Response>;

function renderApprovals({
  detail = recommendationDetail(),
  answerDecision = () => Promise.resolve(jsonResponse({ ...HOLDING, status: "approved" })),
  role = "supervisor",
  target = null,
  sim = SIM_LIVE_DAY_29,
}: {
  detail?: RecommendationDetailDto;
  answerDecision?: Answer;
  role?: Role;
  target?: string | null;
  sim?: SimStatusDto;
} = {}) {
  const posts: string[] = [];
  const fetchMock = vi.fn(
    stubApi(
      {
        "/api/sim": sim,
        "/api/plant": PLANT_WITH_SAND_MIXER,
        "/api/recommendations": [{ ...HOLDING, status: detail.status, target }, LEAKS],
        "/api/recommendations/3": { ...detail, target },
      },
      {
        "/api/recommendations/3/decision": (init) => {
          posts.push(String(init?.body));
          return answerDecision();
        },
      },
    ),
  );
  vi.stubGlobal("fetch", fetchMock);
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <RoleProvider initialRole={role}>
        <MemoryRouter initialEntries={["/approvals?id=3"]}>
          <ApprovalsPage />
        </MemoryRouter>
      </RoleProvider>
    </QueryClientProvider>,
  );
  return { posts };
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("ApprovalsPage", () => {
  it("sends one approval however often Approve is clicked", async () => {
    const user = userEvent.setup();
    const { posts } = renderApprovals({ answerDecision: () => new Promise<Response>(() => {}) });

    const approve = await screen.findByRole("button", { name: "Approve" });
    await user.click(approve);
    await user.click(approve);

    expect(approve).toBeDisabled();
    expect(posts).toEqual([JSON.stringify({ decision: "approve", name: "Supervisor" })]);
  });

  it("confirms an approval with a toast", async () => {
    const user = userEvent.setup();
    renderApprovals();

    await user.click(await screen.findByRole("button", { name: "Approve" }));

    expect(
      await screen.findByText("Approved. The operator has been sent the instruction."),
    ).toBeInTheDocument();
  });

  it("keeps the approved recommendation open with its new status", async () => {
    const user = userEvent.setup();
    let approved = false;
    const approvedDetail = recommendationDetail({
      status: "approved",
      history: [
        ...recommendationDetail().history,
        {
          id: 2,
          ts_sim: SIM_LIVE_DAY_29.now_ts,
          ts_wall: SIM_LIVE_DAY_29.now_ts,
          entity_type: "recommendation",
          entity_id: 3,
          event_type: "status_changed",
          actor_role: "supervisor",
          actor_name: "Supervisor",
          payload: { status: "approved", params: { hold_target_min: 15 } },
        },
      ],
    });
    vi.stubGlobal(
      "fetch",
      vi.fn(
        stubApi(
          { "/api/sim": SIM_LIVE_DAY_29 },
          {
            "/api/recommendations": () =>
              Promise.resolve(
                jsonResponse([{ ...HOLDING, status: approved ? "approved" : "proposed" }, LEAKS]),
              ),
            "/api/recommendations/3": () =>
              Promise.resolve(jsonResponse(approved ? approvedDetail : recommendationDetail())),
            "/api/recommendations/9": () =>
              Promise.resolve(jsonResponse(recommendationDetail({ ...LEAKS }))),
            "/api/recommendations/3/decision": () => {
              approved = true;
              return Promise.resolve(jsonResponse({ ...HOLDING, status: "approved" }));
            },
          },
        ),
      ),
    );
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <RoleProvider>
          <MemoryRouter initialEntries={["/approvals?id=3"]}>
            <ApprovalsPage />
          </MemoryRouter>
        </RoleProvider>
      </QueryClientProvider>,
    );

    await user.click(await screen.findByRole("button", { name: "Approve" }));

    expect(await screen.findByText("Approved by the Supervisor at 10:30")).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Waiting (1)" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Review the next one" }));

    const waiting = screen.getByRole("list", { name: "Waiting recommendations" });
    expect(within(waiting).getByRole("button", { current: true })).toHaveTextContent(
      "Repair compressed-air leaks",
    );
  });

  it("explains a decision someone else already made", async () => {
    const user = userEvent.setup();
    const message =
      "This recommendation was already approved by the Supervisor at 14:36. No change was made.";
    renderApprovals({ answerDecision: () => Promise.resolve(jsonResponse({ message }, 409)) });

    await user.click(await screen.findByRole("button", { name: "Approve" }));

    expect(await screen.findByText(message)).toBeInTheDocument();
  });

  it("shows the owner the recommendation without decision buttons", async () => {
    renderApprovals({ role: "owner" });

    expect(await screen.findByText(SUPERVISOR_DECIDES)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Approve" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Reject" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Decide later" })).toBeNull();
  });

  it("lets the keyboard reach the detail, which scrolls on its own beside a long list", async () => {
    renderApprovals();

    const detail = await screen.findByRole("region", { name: "Selected recommendation" });

    expect(detail).toHaveAttribute("tabindex", "0");
    expect(
      within(detail).getByRole("heading", { name: "Set a furnace holding-time target" }),
    ).toBeInTheDocument();
  });

  it("shows the limit that blocks a recommendation, and no Approve button", async () => {
    const limit = "The plan would need 1,240 kW in the 18:00 slot, above the 1,187 kW limit.";
    renderApprovals({
      detail: recommendationDetail({
        status: "blocked",
        constraint_report: {
          passed: false,
          results: [{ name: "demand_limit_and_capacity", passed: false, message: limit }],
        },
      }),
    });

    const checks = await screen.findByRole("list", { name: "Limits checked" });
    const failed = within(checks).getByRole("listitem");
    expect(failed).toHaveTextContent("Demand limit and furnace capacity");
    expect(failed).toHaveTextContent(limit);
    expect(within(failed).getByRole("img", { name: "Not met" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Approve" })).toBeNull();
  });

  it("lists waiting recommendations by rupees per day", async () => {
    renderApprovals();

    const waiting = await screen.findByRole("list", { name: "Waiting recommendations" });
    expect(
      within(waiting)
        .getAllByRole("button")
        .map((row) => within(row).getByText(/^Set a|^Repair/).textContent),
    ).toEqual(["Set a furnace holding-time target", "Repair compressed-air leaks"]);
  });

  it("names the machine a recommendation is for, not its code", async () => {
    renderApprovals({ target: "M-SAND" });

    const detail = await screen.findByRole("region", { name: "Selected recommendation" });
    expect(await within(detail).findByText("Sand mixer motor")).toBeInTheDocument();
    const waiting = screen.getByRole("list", { name: "Waiting recommendations" });
    expect(within(waiting).getByText("Sand mixer motor")).toBeInTheDocument();
    expect(screen.queryByText("M-SAND")).toBeNull();
  });

  it("keeps the decision buttons off in Story mode and offers Live mode beside them", async () => {
    renderApprovals({ sim: SIM_DAY_66 });

    expect(await screen.findByRole("button", { name: "Approve" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Try it in Live mode" })).toBeEnabled();
  });

  it("lists what happens after an approval, step by step", async () => {
    renderApprovals();

    const steps = await screen.findByRole("list", { name: "If you approve" });
    expect(
      within(steps)
        .getAllByRole("listitem")
        .map((step) => step.textContent),
    ).toEqual([
      "The operator gets the instruction on WhatsApp, in Hindi.",
      "The change takes effect when the operator replies 1 Done.",
      "For the next 3 working days, the guardrails check output and rejects.",
      "After that, the saving counts in Savings on each day the guardrails hold.",
    ]);
  });

  it("says a melting plan takes effect at once and is not checked by the guardrails", async () => {
    renderApprovals({
      detail: recommendationDetail({ action_code: "A6", source_type: "schedule_plan" }),
    });

    const steps = await screen.findByRole("list", { name: "If you approve" });
    expect(
      within(steps)
        .getAllByRole("listitem")
        .map((step) => step.textContent),
    ).toEqual([
      "The plan takes effect at once, and the furnaces follow it.",
      "Melting plans are routine, so the guardrails do not check them.",
    ]);
  });

  it("gives the time until a machine's alarm level in weeks too", async () => {
    renderApprovals({
      detail: recommendationDetail({ action_code: "A10", evidence: { days_to_alarm: 69 } }),
    });

    expect(await screen.findByText("Time until the alarm level")).toBeInTheDocument();
    expect(screen.getByText("69 days, about 10 weeks")).toBeInTheDocument();
  });

  it("leaves out the saving step for a change that saves no energy", async () => {
    renderApprovals({ detail: recommendationDetail({ expected_kwh_per_day: 0 }) });

    const steps = await screen.findByRole("list", { name: "If you approve" });
    expect(within(steps).getAllByRole("listitem")).toHaveLength(3);
  });

  it("dates the measurements, because the screen they came from has moved on since", async () => {
    renderApprovals();

    expect(await screen.findByText(/^Measured when this was recommended, on /)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "See it now on Furnace" })).toHaveAttribute(
      "href",
      "/furnace",
    );
  });
});
