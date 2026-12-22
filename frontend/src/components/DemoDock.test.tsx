import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { MemoryRouter, useLocation } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { SimStatusDto } from "../api/types";
import { CHAPTERS, jsonResponse, SIM_DAY_66, stubApi } from "../test/fixtures";
import { DemoDock } from "./DemoDock";

const STORY: SimStatusDto = { ...SIM_DAY_66, chapters: CHAPTERS };
const LIVE: SimStatusDto = { ...STORY, mode: "live" };

function OpenScreen() {
  return <p>Screen {useLocation().pathname}</p>;
}

/** The dock inside a router, as in the app; its phone sheet starts closed. */
function DockOnHome() {
  const [sheetOpen, setSheetOpen] = useState(false);
  return (
    <MemoryRouter>
      <OpenScreen />
      <DemoDock sheetOpen={sheetOpen} onSheetOpenChange={setSheetOpen} />
    </MemoryRouter>
  );
}

function renderDock(sim: SimStatusDto = STORY, stepAnswer?: () => Promise<Response>) {
  const posts: { path: string; body: string }[] = [];
  const answer = (path: string) => (init: RequestInit | undefined) => {
    posts.push({ path, body: String(init?.body) });
    if (path === "/api/sim/step" && stepAnswer !== undefined) return stepAnswer();
    return Promise.resolve(jsonResponse(sim));
  };
  vi.stubGlobal(
    "fetch",
    vi.fn(
      stubApi(
        { "/api/sim": sim },
        Object.fromEntries(
          ["/api/sim/seek", "/api/sim/step", "/api/sim/mode", "/api/sim/reset"].map((path) => [
            path,
            answer(path),
          ]),
        ),
      ),
    ),
  );
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <DockOnHome />
    </QueryClientProvider>,
  );
  return { posts };
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("DemoDock", () => {
  it("lists the nine chapters and moves the story to the one chosen", async () => {
    const user = userEvent.setup();
    const { posts } = renderDock();

    await user.click(await screen.findByRole("button", { name: "Chapters" }));
    const menu = screen.getByRole("list", { name: "Chapters" });
    expect(
      within(menu)
        .getAllByRole("button")
        .map((button) => button.textContent),
    ).toEqual([
      "Day 1: The kit is installed and baseline learning starts.",
      "Day 7: The compressor was left on all Sunday.",
      "Day 29: Improvement starts.",
      "Day 32: The first Time-of-Day melting plan.",
      "Day 38: A new air leak is found.",
      "Day 49: The sand plant was left on and is switched off.",
      "Day 66: A bearing warning on the sand mixer motor.",
      "Day 82: The guardrail catches a rise in rejects.",
      "Day 112: The verified-savings report.",
    ]);
    await user.click(
      within(menu).getByRole("button", { name: "Day 38: A new air leak is found." }),
    );

    expect(posts).toEqual([{ path: "/api/sim/seek", body: '{"day":38}' }]);
  });

  it("opens the screen where a chapter's event can be seen", async () => {
    const user = userEvent.setup();
    renderDock();

    await user.click(await screen.findByRole("button", { name: "Chapters" }));
    const chapter = screen.getByRole("button", { name: /^Day 82:/ });
    expect(chapter).toHaveAccessibleDescription("Opens Savings");
    await user.click(chapter);

    expect(screen.getByText("Screen /savings")).toBeInTheDocument();
    expect(screen.queryByRole("list", { name: "Chapters" })).not.toBeInTheDocument();
  });

  it("closes the chapter menu on Escape and on a click elsewhere", async () => {
    const user = userEvent.setup();
    renderDock();
    const toggle = await screen.findByRole("button", { name: "Chapters" });

    await user.click(toggle);
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("list", { name: "Chapters" })).not.toBeInTheDocument();
    expect(toggle).toHaveFocus();

    await user.click(toggle);
    await user.click(screen.getByText("Screen /"));
    expect(screen.queryByRole("list", { name: "Chapters" })).not.toBeInTheDocument();
  });

  it("names the chapter the story is in", async () => {
    renderDock();

    expect(
      await screen.findByText("A bearing warning on the sand mixer motor."),
    ).toBeInTheDocument();
  });

  it("shows the day as Day 66 of 112", async () => {
    renderDock();

    expect(await screen.findByText("Day 66 of 112")).toBeInTheDocument();
  });

  it("asks before resetting the demo", async () => {
    const user = userEvent.setup();
    const { posts } = renderDock();

    await user.click(await screen.findByRole("button", { name: "Reset demo" }));
    let dialog = screen.getByRole("dialog");
    expect(within(dialog).getByRole("button", { name: "Reset demo" })).toBeInTheDocument();
    // Focus starts on the safe choice, so pressing Enter does not reset the demo.
    expect(within(dialog).getByRole("button", { name: "Keep current state" })).toHaveFocus();
    await user.click(within(dialog).getByRole("button", { name: "Keep current state" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(posts).toEqual([]);

    await user.click(screen.getByRole("button", { name: "Reset demo" }));
    dialog = screen.getByRole("dialog");
    await user.click(within(dialog).getByRole("button", { name: "Reset demo" }));
    expect(posts).toEqual([{ path: "/api/sim/reset", body: "undefined" }]);
  });

  it("steps the clock forward in Live mode only", async () => {
    const user = userEvent.setup();
    const { posts } = renderDock(LIVE);

    await user.click(await screen.findByRole("button", { name: "+1 hour" }));

    expect(posts).toEqual([{ path: "/api/sim/step", body: '{"minutes":60}' }]);
  });

  it("runs +1 day as eight 3-hour steps, so the screens follow the clock", async () => {
    // One request for a whole day kept the hosted demo busy for half a minute with nothing
    // moving on screen.
    const user = userEvent.setup();
    const { posts } = renderDock(LIVE);

    await user.click(await screen.findByRole("button", { name: "+1 day" }));

    await waitFor(() => expect(posts).toHaveLength(8));
    expect(new Set(posts.map((post) => post.body))).toEqual(new Set(['{"minutes":180}']));
    await waitFor(() => expect(screen.getByRole("button", { name: "+1 day" })).toBeInTheDocument());
  });

  it("shows the hours done and stops the day when asked", async () => {
    const user = userEvent.setup();
    let release: (() => void) | undefined;
    const { posts } = renderDock(LIVE, () => {
      return new Promise((resolve) => {
        release = () => resolve(jsonResponse(LIVE));
      });
    });

    await user.click(await screen.findByRole("button", { name: "+1 day" }));
    expect(
      await screen.findByText("Running the plant forward a day: 0 of 24 hours done."),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "+1 hour" })).toBeDisabled();
    release?.();
    expect(
      await screen.findByText("Running the plant forward a day: 3 of 24 hours done."),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Stop" }));
    release?.();

    await waitFor(() => expect(screen.getByRole("button", { name: "+1 day" })).toBeInTheDocument());
    expect(posts).toHaveLength(2);
    expect(screen.queryByText(/hours done/)).not.toBeInTheDocument();
  });

  it("has no step buttons in Story mode", async () => {
    renderDock();

    await screen.findByRole("button", { name: "Chapters" });
    expect(screen.queryByRole("button", { name: "+1 hour" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "+1 day" })).not.toBeInTheDocument();
  });

  it("says it is switching while Live mode starts", async () => {
    // Starting Live mode takes several seconds on the hosted demo.
    const user = userEvent.setup();
    let release: (() => void) | undefined;
    vi.stubGlobal(
      "fetch",
      vi.fn(
        stubApi(
          { "/api/sim": STORY },
          {
            "/api/sim/mode": () =>
              new Promise((resolve) => {
                release = () => resolve(jsonResponse(LIVE));
              }),
          },
        ),
      ),
    );
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <DockOnHome />
      </QueryClientProvider>,
    );

    await user.click(await screen.findByRole("radio", { name: "Live" }));

    expect(
      await screen.findByText("Switching to Live mode. This can take a few seconds."),
    ).toBeInTheDocument();
    release?.();
    await waitFor(() =>
      expect(screen.queryByText(/Switching to Live mode/)).not.toBeInTheDocument(),
    );
  });

  it("switches the story to Live mode", async () => {
    const user = userEvent.setup();
    const { posts } = renderDock();

    await user.click(await screen.findByRole("radio", { name: "Live" }));

    expect(posts).toEqual([{ path: "/api/sim/mode", body: '{"mode":"live"}' }]);
  });
});
