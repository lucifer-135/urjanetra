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
