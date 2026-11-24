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

const LANE_PX = 40;
const BLOCK_INSET_PX = 6;
const MIN_LANES = 2;
// A block wider than this many minutes has room for its "H3" label at the strip's minimum width.
const LABEL_MIN_MINUTES = 40;
const BAND_CLASSES = { peak: "bg-peak-band", solar: "bg-sun-band", normal: "" } as const;

type DayStripProps = {
  heats: StripHeat[];
  segments: Segment[];
  dayStartTs: number;
  nowTs: number;
  /** Fill the strip from midnight to now when it first appears (DESIGN.md section 13). */
  animate?: boolean;
  /** How the summary names the day: "Today", or the date of a past day. */
  dayLabel?: string;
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
                {segments.map((segment) => (
                  <div
                    key={segment.startMin}
                    className={`absolute inset-y-0 ${BAND_CLASSES[segment.slot]}`}
                    style={span(segment.startMin, segment.endMin)}
                  />
                ))}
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
        {/* The lane and block labels are codes; first-time readers need them spelled out. */}
        <p className="mt-2 text-sm text-lichen">
          F1 and F2 are the two induction furnaces. Each block is one heat (H1, H2 and so on), and a
          dashed block is planned. Point at a block to see its times.
        </p>
      </figure>
    </Tooltip.Provider>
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
          className={`absolute flex overflow-hidden border border-forest ${block.planned ? "border-dashed" : ""}`}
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

function BandLabels({ segments }: { segments: Segment[] }) {
  return (
    <div aria-hidden className="relative h-6 text-xs font-medium text-lichen">
      {segments.map((segment) => (
        <span
          key={segment.startMin}
          title={segment.label}
          className="absolute top-1 truncate px-1"
          style={span(segment.startMin, segment.endMin)}
        >
          {segment.label}
        </span>
      ))}
    </div>
  );
}

function Ticks({
  segments,
  now,
}: {
  segments: Segment[];
  now: { minute: number; label: string } | null;
}) {
  // Ticks sit at the tariff boundaries, the times that matter for cost (DESIGN.md section 7).
  const boundaries = [...new Set([0, ...segments.map((segment) => segment.endMin)])];
  return (
    <div aria-hidden className="relative h-6 text-xs font-medium text-lichen">
      {boundaries.map((minute) => (
        <span
          key={minute}
          className={`absolute top-1 ${edgeShift(minute)}`}
          style={{ left: pct(minute) }}
        >
          {tickLabel(minute)}
        </span>
      ))}
      {now !== null && (
        <span
          className={`absolute top-1 bg-mist px-1 font-semibold whitespace-nowrap text-forest ${edgeShift(now.minute)}`}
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

function span(startMin: number, endMin: number) {
  return { left: pct(startMin), width: pct(endMin - startMin) };
}

function pct(minutes: number): string {
  return `${(minutes / DAY_MINUTES) * 100}%`;
}

function edgeShift(minute: number): string {
  if (minute <= 0) return "";
  return minute >= DAY_MINUTES ? "-translate-x-full" : "-translate-x-1/2";
}

function tickLabel(minute: number): string {
  const hours = String(Math.floor(minute / 60)).padStart(2, "0");
  const minutes = minute % 60;
  return minutes === 0 ? hours : `${hours}:${String(minutes).padStart(2, "0")}`;
}

function nowLabel(nowMin: number, nowTs: number): string {
  // A clock at the end of the day sits on the next midnight, which belongs to this day.
  return nowMin >= DAY_MINUTES ? "24:00" : formatPlantTime(nowTs);
}
