import { useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router";
import { ApiError, apiGet, SERVER_UNREACHABLE } from "../api/client";
import { clockQuery, useSim } from "../api/queries";
import type { HeatDto } from "../api/types";
import { ChartPanel } from "../charts/ChartPanel";
import { bestQuartileMin, heatScatterOptions } from "../charts/options/heatScatter";
import { RangePicker, type DateRange } from "../components/RangePicker";
import { ScrapAndTapping } from "../components/ScrapAndTapping";
import { formatPlantDate, formatPlantTime, plantMidnight } from "../lib/format";
import { PanelSkeleton } from "../components/Skeleton";
import { SortableHeader } from "../components/SortableHeader";
import { useTableSort } from "../lib/sort";
import { Term } from "../components/Term";

const DAY_SECONDS = 86_400;
const FIRST_DATE = "2026-01-05";
// The holding-time target the supervisor approves in week 5 (PRD.md section 5).
const HOLD_TARGET_MIN = 15;
// The induction furnace norm (PRD.md section 3), what a heat's kWh per tonne is compared with.
const FURNACE_NORM_KWH_PER_T = 620;

/** Furnace practice: kWh per tonne against holding minutes, and every heat in a table. */
export function FurnacePage() {
  const simQuery = useSim();
  const sim = simQuery.data;
  const [chosen, setChosen] = useState<DateRange | null>(null);
  const range = chosen ?? (sim === undefined ? null : { date: sim.date, span: "week" as const });

  const fromTs =
    range === null ? 0 : plantMidnight(range.date) - (range.span === "week" ? 6 * DAY_SECONDS : 0);
  const toTs = range === null ? 0 : plantMidnight(range.date) + DAY_SECONDS;
  const heats = useQuery({
    ...clockQuery(sim, "heats-range", range?.date, range?.span),
    enabled: sim !== undefined && range !== null,
    queryFn: () => apiGet("/api/heats", { query: { from: fromTs, to: toTs, as_of: sim?.now_ts } }),
  });

  const error = simQuery.error ?? heats.error;
  if (error !== null) {
    return (
      <p
        role="alert"
        className="max-w-[72ch] rounded-panel border border-brick bg-paper p-4 text-brick"
      >
        {error instanceof ApiError ? error.message : SERVER_UNREACHABLE}
      </p>
    );
  }
  if (sim === undefined || range === null) return <Loading />;

  return (
    <div className="space-y-8">
      <h1 className="font-display text-[24px] leading-8 font-semibold md:text-[36px] md:leading-[44px]">
        Furnace heats
      </h1>
      <RangePicker range={range} minDate={FIRST_DATE} maxDate={sim.date} onChange={setChosen} />
      {heats.data === undefined ? (
        <Loading />
      ) : heats.data.length === 0 ? (
        <p className="max-w-[72ch] text-lichen">
          No heats were tapped in this {range.span}. Heats appear when they are tapped.
        </p>
      ) : (
        <Heats heats={heats.data} />
      )}
    </div>
  );
}

function Heats({ heats }: { heats: HeatDto[] }) {
  const bestQuarter = bestQuartileMin(heats.map((heat) => heat.hold_min));
  const options = useMemo(
    () => heatScatterOptions(heats, HOLD_TARGET_MIN, bestQuarter),
    [heats, bestQuarter],
  );
  const above = heats.filter((heat) => heat.hold_min > HOLD_TARGET_MIN).length;
  const summary =
    `${heats.length} heats: ${above} held metal longer than the ${HOLD_TARGET_MIN}-minute ` +
    `target. The best quarter of heats held for ${bestQuarter} minutes or less.`;

  return (
    <>
      <ChartPanel
        title="Energy per tonne against holding time"
        summary={summary}
        options={options}
        table={<HeatTable heats={heats} compact />}
      />
      <section>
        <h2 className="mb-3 font-display text-[21px] leading-7 font-semibold">Heats</h2>
        <div className="overflow-x-auto">
          <HeatTable heats={heats} highlight />
        </div>
        <p className="mt-2 text-sm text-lichen">
          <Term name="sec">kWh per tonne of liquid metal</Term>, compared with the{" "}
          {FURNACE_NORM_KWH_PER_T} kWh per tonne norm for induction furnaces. Simulated.
        </p>
      </section>
      <ScrapAndTapping heats={heats} />
    </>
  );
}

function HeatTable({
  heats,
  compact = false,
  highlight = false,
}: {
  heats: HeatDto[];
  compact?: boolean;
  /** Mark the heat named in ?heat= (from Jump to) and scroll it into view. */
  highlight?: boolean;
}) {
  const [params] = useSearchParams();
  const wanted = highlight ? params.get("heat") : null;
  useEffect(() => {
    if (wanted === null) return;
    document.getElementById(`heat-${wanted}`)?.scrollIntoView({ block: "center" });
  }, [wanted, heats]);
  const { rows, sort, toggle } = useTableSort(heats, {
    heat: (heat) => heat.id,
    tapped: (heat) => heat.tap_ts,
    furnace: (heat) => heat.furnace,
    alloy: (heat) => heat.alloy,
    charge: (heat) => heat.charge_t,
    holding: (heat) => heat.hold_min,
    lid: (heat) => heat.lid_open_min,
    scrap: (heat) => heat.scrap_grade,
    kwh: (heat) => heat.kwh_per_t,
    norm: (heat) => heat.kwh_per_t - FURNACE_NORM_KWH_PER_T,
    target: (heat) => (heat.hold_min > HOLD_TARGET_MIN ? 1 : 0),
  });
  const header = { sort, onSort: toggle, className: "py-2" };
  return (
    <table className="w-full min-w-[640px] text-sm">
      <caption className="sr-only">Heats, newest last</caption>
      <thead className="text-left text-lichen">
        <tr className="border-b border-rule">
          <SortableHeader label="Heat" sortKey="heat" {...header} />
          {!compact && <SortableHeader label="Tapped" sortKey="tapped" {...header} />}
          {!compact && <SortableHeader label="Furnace" sortKey="furnace" {...header} />}
          {!compact && <SortableHeader label="Alloy" sortKey="alloy" {...header} />}
          {!compact && <SortableHeader label="Charge" sortKey="charge" numeric {...header} />}
          <SortableHeader label="Holding" sortKey="holding" numeric {...header} />
          {!compact && <SortableHeader label="Lid open" sortKey="lid" numeric {...header} />}
          {!compact && <SortableHeader label="Scrap" sortKey="scrap" {...header} />}
          <SortableHeader label="kWh per tonne" sortKey="kwh" numeric {...header} />
          {!compact && <SortableHeader label="Against norm" sortKey="norm" numeric {...header} />}
          <SortableHeader label="Target" sortKey="target" {...header} className="py-2 pl-4" />
        </tr>
      </thead>
      <tbody>
        {rows.map((heat) => {
          const above = heat.hold_min > HOLD_TARGET_MIN;
          const againstNorm = Math.round(heat.kwh_per_t - FURNACE_NORM_KWH_PER_T);
          return (
            <tr
              key={heat.id}
              id={highlight ? `heat-${heat.id}` : undefined}
              aria-current={heat.id === wanted ? "true" : undefined}
              className="scroll-mt-24 border-b border-rule aria-[current=true]:bg-field-tint aria-[current=true]:font-medium"
            >
              <td className="py-1">{heat.id}</td>
              {!compact && (
                <td className="py-1">
                  {formatPlantDate(heat.tap_ts).split(" ").slice(1).join(" ")},{" "}
                  {formatPlantTime(heat.tap_ts)}
                </td>
              )}
              {!compact && <td className="py-1">{heat.furnace}</td>}
              {!compact && (
                <td className="py-1">{heat.alloy === "sg" ? "SG iron" : "Grey iron"}</td>
              )}
              {!compact && <td className="py-1 text-right">{heat.charge_t.toFixed(2)} t</td>}
              <td className="py-1 text-right">{heat.hold_min} min</td>
              {!compact && <td className="py-1 text-right">{heat.lid_open_min} min</td>}
              {!compact && <td className="py-1">{SCRAP_LABELS[heat.scrap_grade]}</td>}
              <td className="py-1 text-right">{Math.round(heat.kwh_per_t)}</td>
              {!compact && (
                <td className="py-1 text-right">
                  {againstNorm >= 0 ? `+${againstNorm}` : againstNorm}
                </td>
              )}
              <td className="py-1 pl-4">
                {above ? (
                  <span className="rounded-chip border border-brick px-1.5 text-xs font-medium text-brick">
                    Above target
                  </span>
                ) : (
                  <span className="text-xs text-lichen">Within target</span>
                )}
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

const SCRAP_LABELS: Record<HeatDto["scrap_grade"], string> = {
  clean: "Clean",
  mixed: "Mixed",
  rusty: "Rusty",
};

function Loading() {
  return <PanelSkeleton label="Loading" />;
}
