import * as Tooltip from "@radix-ui/react-tooltip";
import { useEffect, useRef } from "react";
import {
  DAY_MINUTES,
  heatBlocks,
  heatDescription,
  stripSummary,
  type Block,
  type Segment,
  type StripHeat,
} from "../lib/dayStrip";
import { formatPlantTime } from "../lib/format";
import { usePrefersReducedMotion } from "../lib/motion";
import { BandLabels, BoundaryTicks, edgeShift, pct, span, TariffBands } from "./TariffBands";

const LANE_PX = 40;
const BLOCK_INSET_PX = 6;
const MIN_LANES = 2;
// A block wider than this many minutes has room for its "H3" label at the strip's minimum width.
const LABEL_MIN_MINUTES = 40;

type DayStripProps = {
  heats: StripHeat[];
  segments: Segment[];
  dayStartTs: number;
  nowTs: number;
  /** Fill the strip from midnight to now when it first appears (DESIGN.md section 13). */
  animate?: boolean;
  /** How the summary names the day: "Today", or the date of a past day. */
  dayLabel?: string;
  /** Leave the key out when a strip above already explains the blocks. */
  legend?: boolean;
  /** A summary to use instead of the heats done and planned, such as a plan's. */
  summary?: string;
};

/** One plant day: tariff bands, a lane per furnace with its heats, and the now line. */
export function DayStrip({
  heats,
  segments,
  dayStartTs,
  nowTs,
  animate = false,
  dayLabel = "Today",
  legend = true,
  summary: summaryText,
}: DayStripProps) {
  const reduceMotion = usePrefersReducedMotion();
  const fill = animate && !reduceMotion;
  const blocks = heatBlocks(heats, dayStartTs);
  const lanes = Math.max(MIN_LANES, ...blocks.map((block) => block.lane + 1));
  const summary = summaryText ?? stripSummary(heats, segments, nowTs, dayStartTs, dayLabel);
  const nowMin = (nowTs - dayStartTs) / 60;
  const showNow = nowMin >= 0 && nowMin <= DAY_MINUTES;
  const scroller = useCentredOn(showNow ? nowMin / DAY_MINUTES : null);

  return (
    <Tooltip.Provider delayDuration={200}>
      <figure aria-label={summary} className="m-0">
        <div ref={scroller} className="overflow-x-auto">
          <div className="flex min-w-[960px]">
            <div aria-hidden className="w-8 shrink-0 pt-6 text-xs font-medium text-lichen">
              {Array.from({ length: lanes }, (_, lane) => (
                <div key={lane} className="flex items-center" style={{ height: LANE_PX }}>
                  F{lane + 1}
                </div>
              ))}
            </div>
            <div className="relative flex-1">
              <BandLabels segments={segments} />
              <div className="relative border-y border-rule" style={{ height: lanes * LANE_PX }}>
                <TariffBands segments={segments} />
                {Array.from({ length: lanes - 1 }, (_, lane) => (
                  <div
                    key={lane}
                    className="absolute inset-x-0 border-t border-rule"
                    style={{ top: (lane + 1) * LANE_PX }}
                  />
                ))}
                <div className={`absolute inset-0 ${fill ? "day-strip-fill" : ""}`}>
                  {blocks.map((block) => (
                    <HeatBlock key={`${block.heat.furnace}-${block.heat.startTs}`} block={block} />
                  ))}
                </div>
                {showNow && (
                  <div
                    aria-hidden
                    className={`absolute inset-y-0 w-0.5 bg-forest ${fill ? "day-strip-now-after-fill" : ""}`}
                    style={{ left: pct(nowMin) }}
                  />
                )}
              </div>
              <Ticks
                segments={segments}
                now={showNow ? { minute: nowMin, label: nowLabel(nowMin, nowTs) } : null}
              />
            </div>
          </div>
        </div>
        <p aria-hidden className="mt-2 text-sm text-lichen md:hidden">
          {summary}
        </p>
        {legend && <StripKey planned={blocks.some((block) => block.planned)} />}
      </figure>
    </Tooltip.Provider>
  );
}

/** The lane and block labels are codes; first-time readers need them spelled out. */
function StripKey({ planned }: { planned: boolean }) {
  const swatch = "inline-block h-3 w-6 rounded-[2px] border border-forest";
  return (
    <div className="mt-3 text-sm text-lichen">
      <ul className="flex flex-wrap gap-x-5 gap-y-1">
        <li className="flex items-center gap-2">
          <span aria-hidden className={`${swatch} bg-molten`} />
          Melting
        </li>
        <li className="flex items-center gap-2">
          <span aria-hidden className={`${swatch} bg-molten/55`} />
          Holding
        </li>
        {planned && (
          <li className="flex items-center gap-2">
            <span aria-hidden className={`${swatch} border-dashed`} />
            Planned
          </li>
        )}
        <li className="flex items-center gap-2">
          <span aria-hidden className="inline-block h-3 w-6 rounded-[2px] bg-peak-band" />
          Peak hours
        </li>
        <li className="flex items-center gap-2">
          <span aria-hidden className="inline-block h-3 w-6 rounded-[2px] bg-sun-band" />
          Solar hours
        </li>
      </ul>
      <p className="mt-1">
        F1 and F2 are the two induction furnaces. Each block is one heat; point at it to see its
        times.
      </p>
    </div>
  );
}

function HeatBlock({ block }: { block: Block }) {
  const width = block.x1Min - block.x0Min;
  const meltShare = width > 0 ? (block.meltEndMin - block.x0Min) / width : 1;
  const description = heatDescription(block.heat);
  return (
    <Tooltip.Root>
      <Tooltip.Trigger asChild>
        <div
          tabIndex={0}
          role="img"
          aria-label={description}
          data-planned={String(block.planned)}
          className={`absolute flex overflow-hidden rounded-[3px] border border-forest ${block.planned ? "border-dashed" : ""}`}
          style={{
            ...span(block.x0Min, block.x1Min),
            top: block.lane * LANE_PX + BLOCK_INSET_PX,
            height: LANE_PX - 2 * BLOCK_INSET_PX,
          }}
        >
          {!block.planned && (
            <>
              <div className="h-full bg-molten" style={{ width: `${meltShare * 100}%` }} />
              <div className="h-full flex-1 bg-molten/55" />
            </>
          )}
          {width >= LABEL_MIN_MINUTES && (
            <span className="absolute inset-0 flex items-center justify-center text-xs font-medium text-forest">
              {block.label}
            </span>
          )}
        </div>
      </Tooltip.Trigger>
      <Tooltip.Portal>
        <Tooltip.Content
          sideOffset={6}
          className="max-w-xs rounded-control bg-forest px-2 py-1 text-sm text-paper shadow-md data-[state=closed]:animate-overlay-out data-[state=delayed-open]:animate-pop-in data-[state=instant-open]:animate-pop-in"
        >
          {description}
        </Tooltip.Content>
      </Tooltip.Portal>
    </Tooltip.Root>
  );
}

function Ticks({
  segments,
  now,
}: {
  segments: Segment[];
  now: { minute: number; label: string } | null;
}) {
  return (
    <div aria-hidden className="relative h-6 text-xs font-medium text-lichen">
      <BoundaryTicks segments={segments} />
      {now !== null && (
        <span
          className={`absolute top-1 bg-paper px-1 font-semibold whitespace-nowrap text-forest ${edgeShift(now.minute)}`}
          style={{ left: pct(now.minute) }}
        >
          Now {now.label}
        </span>
      )}
    </div>
  );
}

/** Scrolls the strip's container so `fraction` of its width is in the middle, once. */
function useCentredOn(fraction: number | null) {
  const scroller = useRef<HTMLDivElement>(null);
  const centred = useRef(false);
  useEffect(() => {
    const element = scroller.current;
    if (centred.current || element === null || fraction === null) return;
    centred.current = true;
    if (element.scrollWidth > element.clientWidth) {
      element.scrollLeft = fraction * element.scrollWidth - element.clientWidth / 2;
    }
  }, [fraction]);
  return scroller;
}

function nowLabel(nowMin: number, nowTs: number): string {
  // A clock at the end of the day sits on the next midnight, which belongs to this day.
  return nowMin >= DAY_MINUTES ? "24:00" : formatPlantTime(nowTs);
}
