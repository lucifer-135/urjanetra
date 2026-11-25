import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { SimStatusDto } from "../api/types";
import { RoleProvider, type Role } from "../app/role";
import {
  alertMessage,
  jsonResponse,
  PLANT,
  SIM_DAY_66,
  SIM_LIVE_DAY_29,
  stubApi,
} from "../test/fixtures";
import { AlertsPage } from "./AlertsPage";

const NOW = SIM_LIVE_DAY_29.now_ts;
const LID_SHUT = alertMessage(21, {
  alert_type: "work_instruction",
  recipient_role: "operator",
  sent_language: "hi",
  language: "hi",
  body: "होल्डिंग के दौरान भट्ठी का ढक्कन बंद रखें। काम हो जाए तो 1 भेजें।",
  reply_kind: "operator",
  sent_ts: NOW - 600,
});
const AIR_LEAKS_DONE = alertMessage(20, {
  alert_type: "work_instruction",
  recipient_role: "operator",
  sent_language: "hi",
  language: "hi",
  body: "कंप्रेस्ड एयर की लीकेज ठीक करें।",
  reply_kind: "operator",
  reply_code: "1",
  reply_ts: NOW - 3000,
  sent_ts: NOW - 7200,
});
const PLAN_FOR_SUPERVISOR = alertMessage(19, {
  alert_type: "plan_for_approval",
  sent_ts: NOW - 900,
});

function renderAlerts({ role, sim = SIM_LIVE_DAY_29 }: { role: Role; sim?: SimStatusDto }) {
  const replies: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(
      stubApi(
        {
          "/api/sim": sim,
          "/api/plant": PLANT,
          "/api/alerts": [LID_SHUT, PLAN_FOR_SUPERVISOR, AIR_LEAKS_DONE],
        },
        {
          "/api/alerts/21/reply": (init) => {
            replies.push(String(init?.body));
            return Promise.resolve(
              jsonResponse({ outcome: "done", message: "Thank you. Marked as done at 10:31." }),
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
          <AlertsPage />
        </MemoryRouter>
      </RoleProvider>
    </QueryClientProvider>,
  );
  return { replies };
}

afterEach(() => {
  vi.unstubAllGlobals();
});

function logRows() {
  const log = screen.getByRole("region", { name: "Alert log table" });
  return within(log).getAllByRole("row").slice(1);
}

describe("AlertsPage", () => {
  it("logs only the viewer's messages unless everyone's are asked for", async () => {
    const user = userEvent.setup();
    renderAlerts({ role: "operator" });

    await screen.findByRole("region", { name: "Alert log table" });
    expect(logRows()).toHaveLength(2);
    expect(screen.getByText("Messages sent to the Operator, newest first.")).toBeInTheDocument();

    await user.click(screen.getByRole("checkbox", { name: "Show messages to everyone" }));

    expect(logRows()).toHaveLength(3);
  });

  it("lists the operator's open tasks with their reply buttons", async () => {
    const user = userEvent.setup();
    const { replies } = renderAlerts({ role: "operator" });

    const tasks = await screen.findByRole("region", { name: "Your tasks" });
    const task = await within(tasks).findByRole("listitem");
    expect(task).toHaveTextContent("Work instruction");
    expect(task).toHaveTextContent("होल्डिंग के दौरान भट्ठी का ढक्कन बंद रखें।");

    await user.click(within(task).getByRole("button", { name: "1 Done" }));

    expect(replies).toEqual([JSON.stringify({ code: "1" })]);
    expect(
      await within(tasks).findByText("Thank you. Marked as done at 10:31."),
    ).toBeInTheDocument();
  });

  it("keeps the task buttons off in Story mode", async () => {
    renderAlerts({ role: "operator", sim: { ...SIM_DAY_66, now_ts: NOW } });

    const tasks = await screen.findByRole("region", { name: "Your tasks" });
    expect(await within(tasks).findByRole("button", { name: "1 Done" })).toBeDisabled();
  });

  it("shows the task list only to the operator", async () => {
    renderAlerts({ role: "supervisor" });

    await screen.findByRole("region", { name: "Alert log table" });
    expect(screen.queryByRole("region", { name: "Your tasks" })).toBeNull();
  });
});
