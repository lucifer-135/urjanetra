import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { describe, expect, it } from "vitest";
import { SIM_DAY_66 } from "../test/fixtures";
import type { SimStatusDto } from "./types";
import { clockQuery } from "./queries";

const AN_HOUR_LATER: SimStatusDto = { ...SIM_DAY_66, now_ts: SIM_DAY_66.now_ts + 3600 };

function renderAnswer(initial: { sim: SimStatusDto; part: string }) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
  // The answer names the clock and the part it was asked for; it never arrives for a later
  // clock, so the test sees what is shown while it loads.
  return renderHook(
    ({ sim, part }) =>
      useQuery({
        ...clockQuery(sim, "answer", part),
        queryFn: () =>
          sim === SIM_DAY_66
            ? Promise.resolve(`${part} at ${sim.now_ts}`)
            : new Promise<string>(() => {}),
      }),
    { initialProps: initial, wrapper },
  );
}

describe("clockQuery", () => {
  it("keeps the last answer on screen while the clock moves", async () => {
    const { result, rerender } = renderAnswer({ sim: SIM_DAY_66, part: "week" });
    await waitFor(() => expect(result.current.data).toBe(`week at ${SIM_DAY_66.now_ts}`));

    rerender({ sim: AN_HOUR_LATER, part: "week" });

    expect(result.current.data).toBe(`week at ${SIM_DAY_66.now_ts}`);
    expect(result.current.isPlaceholderData).toBe(true);
  });

  it("does not show one answer in place of another", async () => {
    const { result, rerender } = renderAnswer({ sim: SIM_DAY_66, part: "week" });
    await waitFor(() => expect(result.current.data).toBe(`week at ${SIM_DAY_66.now_ts}`));

    rerender({ sim: AN_HOUR_LATER, part: "day" });

    expect(result.current.data).toBeUndefined();
  });
});
