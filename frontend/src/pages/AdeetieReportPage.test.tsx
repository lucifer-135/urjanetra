import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  AUDIT_CHAIN,
  MV_DAY,
  MV_SUMMARY,
  PLANT,
  SIM_DAY_66,
  stubApi,
  UPGRADES,
  WEEK_KPIS,
} from "../test/fixtures";
import type { MvDayDto } from "../api/types";
import { AdeetieReportPage } from "./AdeetieReportPage";

const BASELINE_KPIS = { ...WEEK_KPIS, period: "month", energy_per_good_t: 1450 };

function renderPack(days: MvDayDto[]) {
  const requests: string[] = [];
  const api = stubApi({
    "/api/sim": SIM_DAY_66,
    "/api/plant": PLANT,
    "/api/mv/days": days,
    "/api/mv/summary": MV_SUMMARY,
    "/api/kpis/summary": BASELINE_KPIS,
    "/api/upgrades": UPGRADES,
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
      <MemoryRouter>
        <AdeetieReportPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return { requests };
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("AdeetieReportPage", () => {
  it("states the verified saving against the scheme's 10% requirement", async () => {
    const notCounted = { ...MV_DAY, date: "2026-03-09", counted: false, avoided_kwh: 5000 };
    const { requests } = renderPack([MV_DAY, { ...MV_DAY, date: "2026-03-08" }, notCounted]);

    const saving = await screen.findByRole("table", { name: "Measured energy saving" });
    // Only counted days: 2,000 kWh avoided against 20,000 kWh expected.
    expect(within(saving).getByRole("row", { name: /Energy saved/ })).toHaveTextContent("10.0%");
    expect(
      within(saving).getByRole("row", { name: /Expected without the changes/ }),
    ).toHaveTextContent("20,000 kWh");
    expect(
      within(saving).getByRole("row", { name: /Baseline energy per tonne/ }),
    ).toHaveTextContent("1,450 kWh/t");
    expect(screen.getByText(/meets the scheme's requirement of at least 10%/)).toBeInTheDocument();
    // The baseline month ends at the start of day 29, 37 days before day 66.
    const baselineEnd = SIM_DAY_66.now_ts - (14 * 60 + 35) * 60 - 37 * 86_400;
    expect(
      requests.some(
        (url) => url.includes("/api/kpis/summary") && url.includes(`as_of=${baselineEnd}`),
      ),
    ).toBe(true);
  });

  it("says so when the verified saving is below 10%", async () => {
    renderPack([{ ...MV_DAY, avoided_kwh: 500, actual_kwh: 9500 }]);

    expect(
      await screen.findByText(/below the scheme's requirement of at least 10%/),
    ).toBeInTheDocument();
  });

  it("lists the upgrades to finance, with the interest support", async () => {
    renderPack([MV_DAY]);

    const table = await screen.findByRole("table", { name: "Upgrades to finance" });
    expect(within(table).getByRole("row", { name: /air compressor/ })).toHaveTextContent(
      "₹2,50,000",
    );
    // 2,50,000 + 1,20,000.
    expect(within(table).getByRole("row", { name: /All upgrades/ })).toHaveTextContent("₹3,70,000");
    expect(screen.getByText(/about ₹18,500 in the first year/)).toBeInTheDocument();
  });

  it("explains that nothing is verified before week 5", async () => {
    renderPack([]);

    expect(await screen.findByText(/No day has been verified yet/)).toBeInTheDocument();
  });
});
