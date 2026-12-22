import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { jsonResponse, SIM_DAY_66, SOLAR_OPTION, stubApi, UPGRADES } from "../test/fixtures";
import { UpgradesPage } from "./UpgradesPage";

function renderUpgrades(handlers: Parameters<typeof stubApi>[1] = {}) {
  const requests: string[] = [];
  const api = stubApi(
    { "/api/sim": SIM_DAY_66, "/api/upgrades/solar": SOLAR_OPTION, "/api/upgrades": UPGRADES },
    handlers,
  );
  vi.stubGlobal(
    "fetch",
    vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      requests.push(String(input));
      return api(input, init);
    }),
  );
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <UpgradesPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return { requests };
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("UpgradesPage", () => {
  it("prices each retrofit from the plant's measured energy, with its payback", async () => {
    renderUpgrades();

    const table = await screen.findByRole("table", { name: "Equipment upgrades and payback" });
    const compressor = within(table).getByRole("row", { name: /air compressor/ });
    expect(compressor).toHaveTextContent("29,189 kWh");
    expect(compressor).toHaveTextContent("₹2,16,862");
    expect(compressor).toHaveTextContent("₹2,50,000");
    expect(compressor).toHaveTextContent("1.2 years");
    expect(within(table).getByRole("row", { name: /LED lighting/ })).toHaveTextContent("9 months");
    expect(screen.getByText(/11 February to 10 March/)).toBeInTheDocument();
  });

  it("opens with a solar result, so the figures are there before any input", async () => {
    const { requests } = renderUpgrades();

    expect(await screen.findByText("₹19,54,000")).toBeInTheDocument();
    expect(requests.filter((url) => url.includes("/api/upgrades/solar"))).toHaveLength(1);
  });

  it("replays rooftop solar and a battery against the plant's load", async () => {
    const user = userEvent.setup();
    const { requests } = renderUpgrades();

    const size = await screen.findByLabelText("Solar array, kWp");
    await user.clear(size);
    await user.type(size, "200");
    await user.click(screen.getByRole("button", { name: "Calculate" }));

    expect(await screen.findByText("₹19,54,000")).toBeInTheDocument();
    expect(screen.getByText("4.1 years")).toBeInTheDocument();
    expect(screen.getByText("238 t")).toBeInTheDocument();
    expect(
      requests.some((url) => url.includes("/api/upgrades/solar") && url.includes("kwp=200")),
    ).toBe(true);
  });

  it("says which sizes it accepts when one is out of range", async () => {
    const user = userEvent.setup();
    renderUpgrades();

    const array = await screen.findByLabelText("Solar array, kWp");
    await user.clear(array);
    await user.type(array, "-5");

    expect(screen.getByRole("button", { name: "Calculate" })).toBeDisabled();
    expect(array).toHaveAccessibleDescription(
      "Enter 0 to 5,000 kWp of solar and 0 to 20,000 kWh of battery, with at least one above 0.",
    );
  });

  it("says calmly that it needs a day of data, instead of showing a fault", async () => {
    renderUpgrades({
      "/api/upgrades": () =>
        Promise.resolve(
          jsonResponse(
            { message: "Upgrade options need at least one full day of meter data." },
            422,
          ),
        ),
    });

    expect(
      await screen.findByText("Upgrade options need at least one full day of meter data."),
    ).toBeInTheDocument();
    expect(screen.queryByRole("alert")).toBeNull();
  });
});
