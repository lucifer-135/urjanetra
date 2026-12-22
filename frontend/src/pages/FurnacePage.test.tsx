import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { HeatDto } from "../api/types";
import { heat, SIM_DAY_66, stubApi } from "../test/fixtures";
import { FurnacePage } from "./FurnacePage";

vi.mock("../charts/useChart", () => ({ useChart: () => ({ current: null }) }));

function renderFurnace(heats: HeatDto[]) {
  vi.stubGlobal("fetch", vi.fn(stubApi({ "/api/sim": SIM_DAY_66, "/api/heats": heats })));
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <FurnacePage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

function heatIds() {
  const table = within(screen.getByRole("region", { name: "Heats table" }));
  return table
    .getAllByRole("row")
    .slice(1)
    .map((row) => within(row).getAllByRole("cell")[0].textContent);
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("FurnacePage", () => {
  it("lists the newest heat first and can show only the heats above the target", async () => {
    const user = userEvent.setup();
    const first: HeatDto = { ...heat(1, "F1", 60), id: "H-1", hold_min: 32 };
    renderFurnace([
      first,
      { ...first, id: "H-2", hold_min: 12, tap_ts: first.tap_ts + 7200 },
      { ...first, id: "H-3", hold_min: 21, tap_ts: first.tap_ts + 14400 },
    ]);

    await screen.findByRole("region", { name: "Heats table" });
    expect(heatIds()).toEqual(["H-3", "H-2", "H-1"]);

    await user.click(screen.getByRole("checkbox", { name: "Only heats above the target (2)" }));

    expect(heatIds()).toEqual(["H-3", "H-1"]);
  });
});
