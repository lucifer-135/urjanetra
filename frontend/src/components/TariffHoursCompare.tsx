import { useQuery } from "@tanstack/react-query";
import { useId, useState, type FormEvent } from "react";
import { ApiError, apiGet, SERVER_UNREACHABLE } from "../api/client";
import type { TariffComparisonDto, TariffOptionDto } from "../api/types";
import { formatInr, formatPct } from "../lib/format";

/**
 * The same day's heats planned under another state's Time-of-Day hours. Hours differ from state
 * to state, so this shows what the plan would look like for a plant elsewhere.
 */
export function TariffHoursCompare({ planDate, asOf }: { planDate: string; asOf: number }) {
  const selectId = useId();
  const tariffs = useQuery({
    queryKey: ["schedule-tariffs"],
    queryFn: () => apiGet("/api/schedule/tariffs"),
    staleTime: Infinity,
  });
  const others = (tariffs.data ?? []).filter((tariff) => tariff.id !== "model");
  const [selected, setSelected] = useState<string | null>(null);
  const [compared, setCompared] = useState<string | null>(null);
  const choice = selected ?? others[0]?.id ?? "";

  const comparison = useQuery({
    queryKey: ["tariff-comparison", planDate, compared],
    enabled: compared !== null,
    staleTime: Infinity,
    queryFn: () =>
      apiGet("/api/schedule/{plan_date}/tariffs/{tariff_id}", {
        path: { plan_date: planDate, tariff_id: compared ?? "" },
        query: { as_of: asOf },
      }),
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    if (choice !== "") setCompared(choice);
  }

  if (others.length === 0) return null;
  const option = others.find((tariff) => tariff.id === compared);
  return (
    <section aria-labelledby="tariff-hours" className="space-y-3">
      <h2 id="tariff-hours" className="font-display text-[21px] leading-7 font-semibold">
        Under another state's tariff hours
      </h2>
      <p className="max-w-[72ch] text-lichen">
        Time-of-Day hours differ from state to state. UrjaNetra can plan the same heats for another
        state's hours, to show what the plan would save there.
      </p>
      <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
        <div>
          <label htmlFor={selectId} className="block text-sm text-lichen">
            Tariff hours
          </label>
          <select
            id={selectId}
            value={choice}
            onChange={(event) => setSelected(event.target.value)}
            className="min-h-11 rounded-control border border-rule bg-paper px-2 hover:border-lichen"
          >
            {others.map((tariff) => (
              <option key={tariff.id} value={tariff.id}>
                {tariff.name}
              </option>
            ))}
          </select>
        </div>
        <button
          type="submit"
          disabled={comparison.isFetching}
          className="min-h-11 rounded-control border border-forest px-4 font-medium text-forest disabled:opacity-50 not-disabled:hover:bg-forest/5"
        >
          Compare
        </button>
      </form>
      {comparison.isFetching && (
        <p role="status" className="text-sm text-lichen">
          Planning the day for these hours. This can take up to 20 seconds.
        </p>
      )}
      {comparison.error !== null && (
        <p role="alert" className="max-w-[72ch] text-brick">
          {comparison.error instanceof ApiError ? comparison.error.message : SERVER_UNREACHABLE}
        </p>
      )}
      {comparison.data !== undefined && option !== undefined && !comparison.isFetching && (
        <Result comparison={comparison.data} option={option} />
      )}
    </section>
  );
}

function Result({
  comparison,
  option,
}: {
  comparison: TariffComparisonDto;
  option: TariffOptionDto;
}) {
  const saving = comparison.habit.cost_inr - comparison.plan.cost_inr;
  const rows = [
    {
      name: "Energy cost",
      habit: formatInr(comparison.habit.cost_inr),
      plan: formatInr(comparison.plan.cost_inr),
      difference: saving >= 0 ? `${formatInr(saving)} less` : `${formatInr(-saving)} more`,
    },
    {
      name: "Peak-hour share",
      habit: formatPct(comparison.habit.shares.peak),
      plan: formatPct(comparison.plan.shares.peak),
      difference: "",
    },
    {
      name: "Solar-hour share",
      habit: formatPct(comparison.habit.shares.solar),
      plan: formatPct(comparison.plan.shares.solar),
      difference: "",
    },
  ];
  return (
    <div className="space-y-2">
      <p>{hoursSentence(option)}</p>
      {comparison.plan.status === "infeasible" ? (
        <p className="max-w-[72ch]">No plan meets every limit under these hours.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[480px] text-sm">
            <caption className="sr-only">
              The same heats under {comparison.name}'s tariff hours
            </caption>
            <thead className="text-left text-lichen">
              <tr className="border-b border-rule">
                <th className="py-2 font-medium">
                  <span className="sr-only">Measure</span>
                </th>
                <th className="py-2 text-right font-medium">Usual pattern</th>
                <th className="py-2 text-right font-medium">Plan for these hours</th>
                <th className="py-2 text-right font-medium">Difference</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.name} className="border-b border-rule">
                  <th scope="row" className="py-2 text-left font-normal">
                    {row.name}
                  </th>
                  <td className="py-2 text-right">{row.habit}</td>
                  <td className="py-2 text-right">{row.plan}</td>
                  <td className="py-2 text-right">{row.difference}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="max-w-[80ch] text-sm text-lichen">
        Only the hours come from the state's order: {option.source} Prices use this plant's normal
        rate with the national rule's minimum differences. Simulated.
      </p>
    </div>
  );
}

/** "Odisha: solar hours 08:00 to 16:00; peak hours 18:00 to 24:00." */
function hoursSentence(option: TariffOptionDto): string {
  const spans = (slot: "solar" | "peak") =>
    option.segments
      .filter((segment) => segment.slot === slot)
      .map((segment) => `${clock(segment.start_minute)} to ${clock(segment.end_minute)}`)
      .join(" and ");
  return `${option.name}: solar hours ${spans("solar")}; peak hours ${spans("peak")}.`;
}

function clock(minute: number): string {
  const hours = String(Math.floor(minute / 60)).padStart(2, "0");
  return `${hours}:${String(minute % 60).padStart(2, "0")}`;
}
