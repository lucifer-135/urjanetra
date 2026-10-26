import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AUDIT_CHAIN, MV_DAY, MV_SUMMARY, PLANT, SIM_DAY_66, stubApi } from "../test/fixtures";
import { SavingsReportPage } from "./SavingsReportPage";

const DAYS = [
  { ...MV_DAY, date: "2026-02-27", avoided_kwh: 900 },
  { ...MV_DAY, date: "2026-03-02", avoided_kwh: 1200 },
  {
    ...MV_DAY,
    date: "2026-03-03",
    state: "drifts" as const,
    reasons: ["Rejects rose above the usual level."],
    avoided_kwh: 800,
    counted: false,
  },
];

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("SavingsReportPage", () => {
  it("totals the month's counted days and lists every verified day", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(
        stubApi({
          "/api/sim": SIM_DAY_66,
          "/api/plant": PLANT,
          "/api/mv/days": DAYS,
          "/api/mv/summary": MV_SUMMARY,
          "/api/audit/chain": AUDIT_CHAIN,
        }),
      ),
    );
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={["/reports/savings"]}>
          <SavingsReportPage />
        </MemoryRouter>
      </QueryClientProvider>,
    );

    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: "Verified savings report, March 2026",
      }),
    ).toBeInTheDocument();
    expect(screen.getByText("Avoided energy").nextElementSibling).toHaveTextContent("1,200 kWh");
    expect(screen.getByText(/1 of 2 verified days count/)).toBeInTheDocument();
    const table = screen.getByRole("table", { name: "Verified days in March 2026" });
    expect(within(table).getAllByRole("row")).toHaveLength(3);
    expect(within(table).getByText("Rejects rose above the usual level.")).toBeInTheDocument();
  });
});
