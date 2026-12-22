import { DAY_MINUTES, SLOT_NAMES, type Segment } from "../lib/dayStrip";

const BAND_CLASSES = { peak: "bg-peak-band", solar: "bg-sun-band", normal: "" } as const;
// A shorter band has no room for its name; its colour and the tick marks still show it.
const LABEL_MIN_MINUTES = 150;
const CROWDED_MINUTES = 90;

/** Where a span of the day sits on a strip, as shares of its width. */
export function span(startMin: number, endMin: number) {
  return { left: pct(startMin), width: pct(endMin - startMin) };
}

export function pct(minutes: number): string {
  return `${(minutes / DAY_MINUTES) * 100}%`;
}

/** The tariff hours as coloured bands, to draw behind a day's heats. */
export function TariffBands({ segments }: { segments: Segment[] }) {
  return segments.map((segment) => (
    <div
      key={segment.startMin}
      className={`absolute inset-y-0 ${BAND_CLASSES[segment.slot]}`}
      style={span(segment.startMin, segment.endMin)}
    />
  ));
}

/** "Solar ₹6.00" above each band; the full words are in the bar at the top of the window. */
export function BandLabels({ segments }: { segments: Segment[] }) {
  return (
    <div aria-hidden className="@container relative h-6 text-xs text-lichen">
      {segments
        .filter((segment) => segment.endMin - segment.startMin >= LABEL_MIN_MINUTES)
        .map((segment) => (
          <span
            key={segment.startMin}
            title={segment.label}
            className="absolute top-1 whitespace-nowrap"
            style={{ left: pct(segment.startMin) }}
          >
            <span className="font-medium text-forest">{SLOT_NAMES[segment.slot]}</span>
            {/* A three-hour band has room for its price only on a wide strip. */}
            <span className="hidden @xl:inline"> ₹{segment.price.toFixed(2)}</span>
          </span>
        ))}
    </div>
  );
}

/** Ticks at the tariff boundaries, the times that matter for cost (DESIGN.md section 7). */
function boundaryMinutes(segments: Segment[]): number[] {
  return [...new Set([0, ...segments.map((segment) => segment.endMin)])];
}

/**
 * The boundaries as tick labels. On phones a boundary close behind the one before it (18 after
 * 17) has no room, so its label is left out there.
 */
export function BoundaryTicks({ segments }: { segments: Segment[] }) {
  return boundaryMinutes(segments).map((minute, index, all) => (
    <span
      key={minute}
      className={`absolute top-1 ${edgeShift(minute)} ${
        index > 0 && minute - all[index - 1] < CROWDED_MINUTES ? "max-sm:hidden" : ""
      }`}
      style={{ left: pct(minute) }}
    >
      {tickLabel(minute)}
    </span>
  ));
}

/** Keeps a label at either end of the strip inside it. */
export function edgeShift(minute: number): string {
  if (minute <= 0) return "";
  return minute >= DAY_MINUTES ? "-translate-x-full" : "-translate-x-1/2";
}

/** "09", or "17:30" when the boundary is not on the hour. */
function tickLabel(minute: number): string {
  const hours = String(Math.floor(minute / 60)).padStart(2, "0");
  const minutes = minute % 60;
  return minutes === 0 ? hours : `${hours}:${String(minutes).padStart(2, "0")}`;
}
