import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { MachineHealthDto } from "../api/types";
import { machine, recommendation, SIM_DAY_66, stubApi } from "../test/fixtures";
import { MachinesPage } from "./MachinesPage";

vi.mock("../charts/useChart", () => ({ useChart: () => ({ current: null }) }));

const COMPRESSOR: MachineHealthDto = {
  ...machine("healthy"),
  motor_id: "M-AIR",
  name: "Air compressor motor",
};
const SAND_MIXER = machine("warning");

function renderMachines(machines: MachineHealthDto[]) {
  const series = { motor_id: "M", ts: [], vib_mm_s: [], temp_c: [], load_pct: [] };
  vi.stubGlobal(
    "fetch",
    vi.fn(
      stubApi({
        "/api/sim": SIM_DAY_66,
        "/api/machines": machines,
        "/api/machines/M-AIR/series": series,
        "/api/machines/M-SAND/series": series,
        "/api/recommendations": [
          {
            ...recommendation(12, "Repair a motor or pump", 0),
            action_code: "A10",
            target: "M-SAND",
          },
        ],
      }),
    ),
  );
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <MachinesPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("MachinesPage", () => {
  it("puts the motor that needs attention first, with its chart open", async () => {
    renderMachines([COMPRESSOR, SAND_MIXER]);

    const motors = await screen.findAllByRole("article");
    expect(motors.map((motor) => motor.getAttribute("aria-labelledby"))).toEqual([
      "motor-M-SAND",
      "motor-M-AIR",
    ]);
    expect(
      await screen.findByRole("heading", { name: "Vibration over the last 14 days, mm/s" }),
    ).toBeInTheDocument();
  });

  it("keeps a healthy motor's chart closed until it is asked for", async () => {
    const user = userEvent.setup();
    renderMachines([COMPRESSOR]);

    const show = await screen.findByRole("button", { name: "Show vibration" });
    expect(screen.queryByRole("heading", { name: /^Vibration over/ })).toBeNull();
    await user.click(show);

    expect(await screen.findByRole("heading", { name: /^Vibration over/ })).toBeInTheDocument();
  });

  it("leads from the warning to the repair that waits for a decision", async () => {
    renderMachines([COMPRESSOR, SAND_MIXER]);

    expect(
      await screen.findByRole("link", { name: "Review the recommended repair" }),
    ).toHaveAttribute("href", "/approvals?id=12");
  });
});
