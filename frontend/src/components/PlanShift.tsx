import { useEffect, useRef, useState } from "react";
import type { SchedulePlanDto } from "../api/types";
import {
  heatBlocks,
  plannedHeat,
  planSummary,
  slotOf,
  type Block,
  type Segment,
} from "../lib/dayStrip";
import { formatInr, formatPct, plantMidnight } from "../lib/format";
import { usePrefersReducedMotion } from "../lib/motion";
import { ProvenanceChip } from "./ProvenanceChip";
import { Segmented } from "./Segmented";
import { BandLabels, BoundaryTicks, pct, TariffBands } from "./TariffBands";

const LANE_PX = 40;
const INSET_PX = 6;
// Long enough to read the usual pattern before the heats move.
const SHOW_USUAL_MS = 1_400;
const STAGGER_MS = 40;
const DAY_MINUTES = 1440;

type Pattern = "usual" | "plan";

const PATTERNS = [
  { value: "usual", label: "Usual pattern" },
  { value: "plan", label: "Melting plan" },
] as const;

/**
 * What a melting plan does, in one picture: the day's heats move from the plant's usual pattern
 * into cheaper hours (DESIGN.md section 8.0). It opens on the usual pattern and moves once by
 * itself when it is on screen; the switch then moves the heats either way. Viewers who ask for
 * less motion see the plan at once.
 */
export function PlanShift({ plan, segments }: { plan: SchedulePlanDto; segments: Segment[] }) {
  const reduced = usePrefersReducedMotion();
  const [pattern, setPattern] = useState<Pattern>(reduced ? "plan" : "usual");
  const strip = useRef<HTMLDivElement>(null);
  const [played, setPlayed] = useState(reduced);

  useEffect(() => {
    if (played) return;
    let timer = 0;
    const play = () => {
      timer = window.setTimeout(() => {
        setPattern("plan");
        setPlayed(true);
      }, SHOW_USUAL_MS);
    };
    if (strip.current === null || typeof IntersectionObserver === "undefined") {
      play();
      return () => window.clearTimeout(timer);
    }
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (!entry.isIntersecting) return;
        observer.disconnect();
        play();
      },
      { threshold: 0.6 },
    );
    observer.observe(strip.current);
    return () => {
      observer.disconnect();
      window.clearTimeout(timer);
    };
  }, [played]);

  const dayStart = plantMidnight(plan.plan_date);
  const usualBlocks = inOrder(heatBlocks(plan.habit_heats.map(plannedHeat), dayStart));
  const planBlocks = inOrder(heatBlocks(plan.heats.map(plannedHeat), dayStart));
  const onPlan = pattern === "plan";
  const blocks = onPlan ? planBlocks : usualBlocks;
  const heats = blocks.map((block) => block.heat);
  const cost = onPlan ? plan.plan_cost_inr : plan.habit_cost_inr;
  const shares = onPlan ? plan.shares : plan.habit_shares;
  const saving = plan.habit_cost_inr - plan.plan_cost_inr;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Segmented
          legend="Show"
          options={PATTERNS}
          value={pattern}
          onChange={(next) => {
            setPlayed(true);
            setPattern(next);
          }}
        />
        <ProvenanceChip kind="projected" />
      </div>
      <dl className="grid grid-cols-2 gap-x-6 gap-y-3 sm:grid-cols-3">
        <div>
          <dt className="text-sm text-lichen">Energy cost</dt>
          <dd className="font-display text-[24px] leading-8 font-semibold">{formatInr(cost)}</dd>
        </div>
        <div>
          <dt className="text-sm text-lichen">Energy in peak hours</dt>
          <dd className="font-display text-[24px] leading-8 font-semibold">
            {formatPct(shares.peak)}
          </dd>
        </div>
        <div className="max-sm:col-span-2">
          <dt className="text-sm text-lichen">Against the usual pattern</dt>
          <dd
            className={`font-display text-[24px] leading-8 font-semibold ${onPlan && saving > 0 ? "text-field" : ""}`}
          >
            {!onPlan
              ? "No change"
              : saving >= 0
                ? `${formatInr(saving)} less`
                : `${formatInr(-saving)} more`}
          </dd>
        </div>
      </dl>
      <figure
        aria-label={planSummary(onPlan ? "Melting plan" : "Usual pattern", heats, segments)}
        className="m-0"
      >
        <div aria-hidden className="flex">
          <div className="w-6 shrink-0 pt-6 text-xs font-medium text-lichen">
            {["F1", "F2"].map((furnace) => (
              <div key={furnace} className="flex items-center" style={{ height: LANE_PX }}>
                {furnace}
              </div>
            ))}
          </div>
          <div ref={strip} className="min-w-0 flex-1">
            <BandLabels segments={segments} />
            {/* The blocks move by a share of this box's width, so they glide without layout. */}
            <div
              className="@container relative overflow-hidden border-y border-rule"
              style={{ height: 2 * LANE_PX }}
            >
              <TariffBands segments={segments} />
              <div className="absolute inset-x-0 border-t border-rule" style={{ top: LANE_PX }} />
              {blocks.map((block, index) => (
                <HeatBar key={index} block={block} index={index} segments={segments} />
              ))}
            </div>
            <div className="relative h-6 text-xs text-lichen">
              <BoundaryTicks segments={segments} />
            </div>
          </div>
        </div>
      </figure>
    </div>
  );
}

function HeatBar({ block, index, segments }: { block: Block; index: number; segments: Segment[] }) {
  const width = block.x1Min - block.x0Min;
  const inPeak = slotOf((block.x0Min + block.meltEndMin) / 2, segments) === "peak";
  return (
    <div
      className={`absolute left-0 overflow-hidden rounded-[3px] border bg-molten transition-[translate,border-color] duration-[900ms] ease-[cubic-bezier(0.65,0,0.35,1)] ${
        inPeak ? "border-brick" : "border-forest"
      }`}
      style={{
        top: INSET_PX,
        height: LANE_PX - 2 * INSET_PX,
        width: pct(width),
        translate: `${(block.x0Min / DAY_MINUTES) * 100}cqw ${block.lane * LANE_PX}px`,
        transitionDelay: `${index * STAGGER_MS}ms`,
      }}
    >
      {/* Holding, after melting, is drawn lighter, as on the day strip. */}
      <div
        className="absolute inset-y-0 right-0 bg-paper/45"
        style={{ left: `${width > 0 ? ((block.meltEndMin - block.x0Min) / width) * 100 : 100}%` }}
      />
    </div>
  );
}

/** The day's first heat moves to the plan's first heat, and so on, so paths cross least. */
function inOrder(blocks: Block[]): Block[] {
  return [...blocks].sort((a, b) => a.x0Min - b.x0Min || a.lane - b.lane);
}
