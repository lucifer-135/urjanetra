import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { RoleProvider, useRole } from "../app/role";
import { heat, SIM_DAY_66, stubApi } from "../test/fixtures";
import { JumpTo, jumpTargets } from "./JumpTo";

function Where() {
  const { role } = useRole();
  return <p>{`role ${role}`}</p>;
}

function renderJumpTo() {
  vi.stubGlobal(
    "fetch",
    vi.fn(stubApi({ "/api/sim": SIM_DAY_66, "/api/heats": [heat(3, "F2", 600)] })),
  );
  const router = createMemoryRouter(
    [
      {
        path: "*",
        element: (
          <>
            <JumpTo />
            <Where />
          </>
        ),
      },
    ],
    { initialEntries: ["/"] },
  );
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <RoleProvider>
        <RouterProvider router={router} />
      </RoleProvider>
    </QueryClientProvider>,
  );
  return router;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("jumpTargets", () => {
  it("finds screens by name or by what they are for", () => {
    const labels = (query: string) => jumpTargets(query, []).map((target) => target.label);
    expect(labels("sav")).toContain("Savings");
    expect(labels("whatsapp")).toEqual(["Alerts"]);
    expect(labels("carbon")).toEqual(["Carbon report"]);
  });

  it("finds a heat by its number", () => {
    expect(jumpTargets("h03", [heat(3, "F2", 600)])[0]).toMatchObject({
      label: "Heat D066-H03",
      path: "/furnace?heat=D066-H03",
    });
  });
});

describe("JumpTo", () => {
  it("opens with Ctrl+K and goes to the chosen screen with the keyboard", async () => {
    const router = renderJumpTo();
    await userEvent.keyboard("{Control>}k{/Control}");

    const box = await screen.findByRole("combobox", { name: "Jump to" });
    await userEvent.type(box, "machine");
    await userEvent.keyboard("{Enter}");

    expect(router.state.location.pathname).toBe("/machines");
    expect(screen.queryByRole("combobox")).toBeNull();
  });

  it("can switch the role being viewed", async () => {
    renderJumpTo();
    await userEvent.click(screen.getByRole("button", { name: /Jump to/ }));
    await userEvent.type(screen.getByRole("combobox"), "owner");
    await userEvent.click(screen.getByRole("option", { name: /View as Owner/ }));

    expect(screen.getByText("role owner")).toBeInTheDocument();
  });

  it("moves through the results with the arrow keys", async () => {
    renderJumpTo();
    await userEvent.keyboard("{Control>}k{/Control}");
    const box = await screen.findByRole("combobox");
    await userEvent.type(box, "report");

    const options = screen.getAllByRole("option");
    expect(options[0]).toHaveAttribute("aria-selected", "true");
    await userEvent.keyboard("{ArrowDown}");
    expect(options[1]).toHaveAttribute("aria-selected", "true");
    expect(box).toHaveAttribute("aria-activedescendant", options[1].id);
  });
});
