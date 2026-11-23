import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AUDIT_CHAIN, CARBON_REPORT, PLANT, SIM_DAY_66, stubApi } from "../test/fixtures";
import { CarbonReportPage } from "./CarbonReportPage";

function renderReport(path = "/reports/carbon") {
  const requests: string[] = [];
  const api = stubApi({
    "/api/sim": SIM_DAY_66,
    "/api/plant": PLANT,
    "/api/carbon": CARBON_REPORT,
    "/api/audit/chain": AUDIT_CHAIN,
  });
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
      <MemoryRouter initialEntries={[path]}>
        <CarbonReportPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return { requests };
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("CarbonReportPage", () => {
  it("shows the month's Scope 2 total, the intensity trend and where the numbers come from", async () => {
    renderReport();

    expect(
      await screen.findByRole("heading", { level: 1, name: "Carbon report, March 2026" }),
    ).toBeInTheDocument();
    expect(screen.getByText("CO₂ from electricity (Scope 2)").nextElementSibling).toHaveTextContent(
      "152.7 t",
    );
    expect(screen.getByText("660 kg")).toBeInTheDocument();
    const trend = screen.getByRole("table", {
      name: "kg CO₂ per tonne of liquid metal, by week",
    });
    expect(within(trend).getAllByRole("row")).toHaveLength(4);
    expect(screen.getAllByText("Simulated").length).toBeGreaterThan(0);
    expect(await screen.findByText(/1,234 records/)).toBeInTheDocument();
  });

  it("gives the carbon in a tonne of good castings for each product, with the heats behind it", async () => {
    renderReport();

    const table = await screen.findByRole("table", {
      name: "kg CO₂ per tonne of good castings, by product",
    });
    const rows = within(table).getAllByRole("row");
    expect(rows.map((row) => row.querySelector("th")?.textContent)).toEqual([
      "Product",
      "Grey iron castings",
      "SG iron castings",
      "All castings",
    ]);
    expect(rows[1]).toHaveTextContent("1,049 kg");
    expect(rows[1]).toHaveTextContent("1,443 kWh/t");
    // 152,670 kg over 144.4 t of good castings.
    expect(rows[3]).toHaveTextContent("1,057 kg");
    expect(screen.getByRole("link", { name: "Download heat-by-heat CSV" })).toHaveAttribute(
      "href",
      expect.stringContaining("/api/export/heat-carbon.csv?from=2026-03-01&to=2026-03-31"),
    );
  });

  it("adds Scope 1 from the diesel the generator burned", async () => {
    const { requests } = renderReport();

    const field = await screen.findByLabelText("Diesel burned by the generator, litres");
    await userEvent.clear(field);
    await userEvent.type(field, "100");
    await userEvent.click(screen.getByRole("button", { name: "Update" }));

    await waitFor(() =>
      expect(requests.some((url) => url.includes("diesel_litres=100"))).toBe(true),
    );
  });

  it("reports the month named in the address", async () => {
    const { requests } = renderReport("/reports/carbon?month=2026-02");

    expect(
      await screen.findByRole("heading", { level: 1, name: "Carbon report, February 2026" }),
    ).toBeInTheDocument();
    expect(
      requests.some((url) => url.includes("from=2026-02-01") && url.includes("to=2026-02-28")),
    ).toBe(true);
  });
});
