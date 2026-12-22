import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { MV_DAY, MV_SUMMARY, SIM_DAY_66, stubApi } from "../test/fixtures";
import { SavingsPage } from "./SavingsPage";

vi.mock("../charts/useChart", () => ({ useChart: () => ({ current: null }) }));

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("SavingsPage", () => {
  it("opens with the total that Home and Overview show, before the daily chart", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(
        stubApi({
          "/api/sim": SIM_DAY_66,
          "/api/mv/days": [MV_DAY],
          "/api/mv/summary": MV_SUMMARY,
        }),
      ),
    );
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <SavingsPage />
        </MemoryRouter>
      </QueryClientProvider>,
    );

    const total = await screen.findByText("₹3,40,000");
    const chart = screen.getByRole("heading", { name: /^Plant energy per day/ });
    expect(total.compareDocumentPosition(chart)).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
    expect(screen.getByRole("link", { name: "Carbon report" })).toHaveAttribute(
      "href",
      "/reports/carbon",
    );
  });
});
