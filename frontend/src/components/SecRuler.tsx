import { formatNumber } from "../lib/format";
import { ProvenanceChip } from "./ProvenanceChip";

type SecRulerProps = {
  label: string;
  min: number;
  max: number;
  baseline: number | null;
  /** The deck's projected target, so it carries a Projected chip. */
  target: number | null;
  current: number | null;
  /** The furnace version's 620 kWh/t norm. */
  norm?: number;
  /** The furnace version's 700-750 kWh/t band for sampled Indian foundries. */
  band?: readonly [number, number];
};

const MINOR_TICK = 50;
const MAJOR_TICK = 100;

/** Energy per tonne on a scale: this week's value against the baseline and the target. */
export function SecRuler({
  label,
  min,
  max,
  baseline,
  target,
  current,
  norm,
  band,
}: SecRulerProps) {
  const share = (value: number) => Math.min(1, Math.max(0, (value - min) / (max - min)));
  const at = (value: number) => `${share(value) * 100}%`;
  // A label near an end of the scale is anchored inside it, so it never leaves the page.
  const anchor = (value: number) =>
    share(value) < 0.2 ? "" : share(value) > 0.8 ? "-translate-x-full" : "-translate-x-1/2";
  const ticks: number[] = [];
  for (let value = Math.ceil(min / MINOR_TICK) * MINOR_TICK; value <= max; value += MINOR_TICK) {
    ticks.push(value);
  }

  return (
    <figure aria-label={describe(label, baseline, target, current, norm, band)} className="m-0">
      <figcaption className="text-sm font-medium text-lichen">{label}</figcaption>
      <div aria-hidden className="relative mt-2 mr-4 ml-4 text-xs">
        <div className="relative h-6">
          {current !== null && (
            <span
              className={`absolute bottom-1 font-semibold whitespace-nowrap text-forest ${anchor(current)}`}
              style={{ left: at(current) }}
            >
              This week {formatNumber(current)}
            </span>
          )}
        </div>
        <div className="relative h-5">
          {band !== undefined && (
            <div
              className="absolute inset-y-0 bg-field-tint"
              style={{ left: at(band[0]), width: `calc(${at(band[1])} - ${at(band[0])})` }}
            />
          )}
          <div className="absolute inset-x-0 top-1/2 h-0.5 -translate-y-1/2 bg-rule" />
          {ticks.map((value) => (
            <div
              key={value}
              className={`absolute top-1/2 w-px -translate-y-1/2 bg-lichen ${value % MAJOR_TICK === 0 ? "h-4" : "h-2"}`}
              style={{ left: at(value) }}
            />
          ))}
          {norm !== undefined && (
            <div className="absolute inset-y-0 w-0.5 bg-lichen" style={{ left: at(norm) }} />
          )}
          {baseline !== null && (
            <div
              className="absolute top-1/2 size-3 -translate-x-1/2 -translate-y-1/2 rounded-full bg-lichen"
              style={{ left: at(baseline) }}
            />
          )}
          {target !== null && (
            // Below the line, pointing up at it, so a nearby square cannot hide it.
            <div
              className="absolute top-1/2 size-0 -translate-x-1/2 border-x-[7px] border-b-[12px] border-x-transparent border-b-field"
              style={{ left: at(target) }}
            />
          )}
          {current !== null && (
            <div
              className="absolute top-1/2 size-3 -translate-x-1/2 -translate-y-1/2 bg-forest"
              style={{ left: at(current) }}
            />
          )}
        </div>
        <div className="relative h-5 text-lichen">
          {ticks
            .filter((value) => value % MAJOR_TICK === 0)
            .map((value) => (
              <span
                key={value}
                className="absolute top-1 -translate-x-1/2"
                style={{ left: at(value) }}
              >
                {formatNumber(value)}
              </span>
            ))}
        </div>
        {/* The target and the baseline each have a row, so their labels cannot overlap. */}
        {target !== null && (
          <div className="relative h-7">
            <span
              className={`absolute top-1 flex items-center gap-1 whitespace-nowrap text-field ${anchor(target)}`}
              style={{ left: at(target) }}
            >
              Target {formatNumber(target)} <ProvenanceChip kind="projected" />
            </span>
          </div>
        )}
        {baseline !== null && (
          <div className="relative h-6">
            <span
              className={`absolute top-1 whitespace-nowrap text-lichen ${anchor(baseline)}`}
              style={{ left: at(baseline) }}
            >
              Adjusted baseline {formatNumber(baseline)}
            </span>
          </div>
        )}
        {(norm !== undefined || band !== undefined) && (
          <p className="text-lichen">
            {norm !== undefined && `Norm ${norm} kWh/t. `}
            {band !== undefined && `Sampled Indian foundries ${band[0]}–${band[1]} kWh/t.`}
          </p>
        )}
      </div>
    </figure>
  );
}

function describe(
  label: string,
  baseline: number | null,
  target: number | null,
  current: number | null,
  norm?: number,
  band?: readonly [number, number],
): string {
  const parts = [
    current !== null && `this week ${formatNumber(current)} kWh/t`,
    baseline !== null && `adjusted baseline ${formatNumber(baseline)} kWh/t`,
    target !== null && `target ${formatNumber(target)} kWh/t (projected)`,
    norm !== undefined && `norm ${norm} kWh/t`,
    band !== undefined && `sampled Indian foundries ${band[0]} to ${band[1]} kWh/t`,
  ].filter((part): part is string => typeof part === "string");
  return `${label}: ${parts.join(", ")}.`;
}
