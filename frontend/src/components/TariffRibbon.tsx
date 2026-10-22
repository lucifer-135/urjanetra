import { DAY_MINUTES, type Segment } from "../lib/dayStrip";

const BAND_CLASSES = { peak: "bg-peak-band", solar: "bg-sun-band", normal: "" } as const;

/** The top bar's mini tariff band: the day's tariff hours, a now marker and the current price. */
export function TariffRibbon({ segments, nowMin }: { segments: Segment[]; nowMin: number }) {
  const current =
    segments.find((segment) => segment.startMin <= nowMin && nowMin < segment.endMin) ??
    segments.at(-1);
  if (current === undefined) return null;

  return (
    <div className="flex min-w-0 items-center gap-3">
      <div
        aria-hidden
        className="relative h-3 w-40 shrink-0 overflow-hidden rounded-chip border border-rule bg-paper lg:w-56"
      >
        {segments.map((segment) => (
          <div
            key={segment.startMin}
            className={`absolute inset-y-0 ${BAND_CLASSES[segment.slot]}`}
            style={{
              left: `${(segment.startMin / DAY_MINUTES) * 100}%`,
              width: `${((segment.endMin - segment.startMin) / DAY_MINUTES) * 100}%`,
            }}
          />
        ))}
        <div
          className="absolute inset-y-0 w-[3px] -translate-x-1/2 bg-molten"
          style={{ left: `${(Math.min(nowMin, DAY_MINUTES) / DAY_MINUTES) * 100}%` }}
        />
      </div>
      <p className="truncate text-sm">
        <span className="text-lichen">Now:</span> {current.label}
      </p>
    </div>
  );
}
