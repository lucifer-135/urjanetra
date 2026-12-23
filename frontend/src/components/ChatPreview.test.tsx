import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { AlertDto, SimStatusDto } from "../api/types";
import type { Role } from "../app/role";
import { alertMessage, jsonResponse, SIM_DAY_66, SIM_LIVE_DAY_29, stubApi } from "../test/fixtures";
import { ChatPreview } from "./ChatPreview";

const SAND_LEFT_ON = alertMessage(12, {
  alert_type: "left_running",
  recipient_role: "operator",
  sent_language: "hi",
  language: "hi",
  body: "ब्रेक के दौरान सैंड प्लांट चल रहा है। काम हो जाए तो 1 भेजें।",
  reply_kind: "operator",
});

function renderChat({
  alerts = [alertMessage(7)],
  role = "supervisor",
  sim = SIM_LIVE_DAY_29,
}: { alerts?: AlertDto[]; role?: Role; sim?: SimStatusDto } = {}) {
  const replies: { url: string; body: string }[] = [];
  const fetchMock = vi.fn(
    stubApi(
      { "/api/alerts": alerts },
      Object.fromEntries(
        alerts.map((alert) => [
          `/api/alerts/${alert.id}/reply`,
          (init: RequestInit | undefined) => {
            replies.push({ url: `/api/alerts/${alert.id}/reply`, body: String(init?.body) });
            return Promise.resolve(
              jsonResponse({
                outcome: "approved",
                message: "Approved. The operator has been sent the instruction.",
              }),
            );
          },
        ]),
      ),
    ),
  );
  vi.stubGlobal("fetch", fetchMock);
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const chatAt = (shownSim: SimStatusDto) => (
    <QueryClientProvider client={client}>
      <ChatPreview sim={shownSim} role={role} plantName="Demo Foundry A" />
    </QueryClientProvider>
  );
  const { rerender } = render(chatAt(sim));
  return { replies, fetchMock, moveClock: (later: SimStatusDto) => rerender(chatAt(later)) };
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("ChatPreview", () => {
  it("marks Hindi message text as Hindi", async () => {
    renderChat({ alerts: [SAND_LEFT_ON], role: "operator" });

    expect(await screen.findByText(SAND_LEFT_ON.body)).toHaveAttribute("lang", "hi");
  });

  // jsdom has no layout, so this guards the rule that makes a browser hold a scrolled list at its
  // newest message while the messages grow, for example when the web font arrives.
  it("anchors the conversation at its newest message", async () => {
    renderChat();
    await screen.findByRole("group", { name: "Reply" });

    const conversation = screen.getByRole("region", { name: "Conversation" });

    expect(conversation).toHaveClass("flex", "flex-col-reverse", "overflow-y-auto");
    expect(conversation.children).toHaveLength(1);
  });

  it("keeps the reader's place in older messages when the clock moves on", async () => {
    const alerts = [alertMessage(7)];
    const { moveClock } = renderChat({ alerts });
    await screen.findByRole("group", { name: "Reply" });
    const conversation = screen.getByRole("region", { name: "Conversation" });
    conversation.scrollTop = -300;

    alerts.unshift(alertMessage(8, { body: "A newer message." }));
    moveClock({ ...SIM_LIVE_DAY_29, now_ts: SIM_LIVE_DAY_29.now_ts + 3600 });
    await screen.findByText("A newer message.");

    expect(conversation.scrollTop).toBe(-300);
  });

  it("asks for the English text when English is chosen", async () => {
    const user = userEvent.setup();
    const { fetchMock } = renderChat({ alerts: [SAND_LEFT_ON], role: "operator" });
    await screen.findByText(SAND_LEFT_ON.body);

    expect(screen.getByRole("radio", { name: "Hindi" })).toBeChecked();
    await user.click(screen.getByRole("radio", { name: "English" }));

    const urls = fetchMock.mock.calls.map(([url]) => String(url));
    expect(urls.some((url) => url.includes("role=operator") && url.includes("lang=en"))).toBe(true);
  });

  it("offers the numbered approval replies and sends 1", async () => {
    const user = userEvent.setup();
    const { replies } = renderChat();
    const replyButtons = await screen.findByRole("group", { name: "Reply" });

    expect(
      within(replyButtons)
        .getAllByRole("button")
        .map((b) => b.textContent),
    ).toEqual(["1 Approve", "2 Reject", "3 Decide later"]);
    await user.click(screen.getByRole("button", { name: "1 Approve" }));

    expect(replies).toEqual([{ url: "/api/alerts/7/reply", body: '{"code":"1"}' }]);
    expect(
      await screen.findByText("Approved. The operator has been sent the instruction."),
    ).toBeInTheDocument();
  });

  it("asks for a reason before sending 2 to an approval message", async () => {
    const user = userEvent.setup();
    const { replies } = renderChat();

    await user.click(await screen.findByRole("button", { name: "2 Reject" }));
    const dialog = screen.getByRole("dialog");
    expect(replies).toEqual([]);
    await user.type(within(dialog).getByRole("textbox"), "The furnace crew is short this week.");
    await user.click(within(dialog).getByRole("button", { name: "Reject" }));

    expect(replies).toEqual([
      {
        url: "/api/alerts/7/reply",
        body: '{"code":"2","reason":"The furnace crew is short this week."}',
      },
    ]);
  });

  it("offers the operator's replies under a work message", async () => {
    renderChat({ alerts: [SAND_LEFT_ON], role: "operator" });
    const replyButtons = await screen.findByRole("group", { name: "Reply" });

    expect(
      within(replyButtons)
        .getAllByRole("button")
        .map((b) => b.textContent),
    ).toEqual(["1 Done", "2 Cannot do it now", "3 Need help"]);
  });

  it("does not take replies in Story mode, says why, and offers Live mode", async () => {
    const user = userEvent.setup();
    const { fetchMock } = renderChat({ sim: SIM_DAY_66 });

    expect(await screen.findByRole("button", { name: "1 Approve" })).toBeDisabled();
    expect(screen.getByText(/The story shows its own replies\./)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Try it in Live mode" }));

    expect(
      fetchMock.mock.calls.some(
        ([url, init]) => String(url) === "/api/sim/mode" && init?.body === '{"mode":"live"}',
      ),
    ).toBe(true);
  });

  it("says under the phone that no real message was sent", async () => {
    renderChat();

    expect(
      screen.getByText("This is a preview of the WhatsApp message. No real message was sent."),
    ).toBeInTheDocument();
  });
});
