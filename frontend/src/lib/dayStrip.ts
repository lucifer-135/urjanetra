// Geometry and text for the day strip (DESIGN.md section 7): tariff bands and furnace heats
// placed on one plant day, in minutes from midnight.
import type { HeatDto, PlannedHeatDto, TariffSegmentDto } from "../api/types";
import { plantMinuteOfDay } from "./format";

export type TariffSlot = TariffSegmentDto["slot"];
export type Segment = {
  startMin: number;
  endMin: number;
  slot: TariffSlot;
  /** Rupees per kWh in this segment. */
  price: number;
  label: string;
};

/** A heat on the strip: one that ran, or one the approved plan still has to run. */
export type StripHeat = {
  label: string;
  number: number;
  furnace: string;
  alloy: HeatDto["alloy"];
  tonnes: number;
  startTs: number;
  meltMin: number;
  holdMin: number;
  kwhPerT: number | null;
  planned: boolean;
};

export type Block = {
  lane: number;
  x0Min: number;
  meltEndMin: number;
  x1Min: number;
  planned: boolean;
  label: string;
  heat: StripHeat;
};

export const DAY_MINUTES = 1440;
const PLAN_SLOT_MINUTES = 15;
// A planned heat is taken as run when a heat started on its furnace within this time of it.
const SAME_HEAT_SECONDS = 30 * 60;
export const SLOT_NAMES: Record<TariffSlot, string> = {
  peak: "Peak",
  solar: "Solar",
  normal: "Normal",
};
const SUMMARY_SLOTS: readonly TariffSlot[] = ["peak", "solar", "normal"];

export function tariffSegments(slots: TariffSegmentDto[]): Segment[] {
  return [...slots]
    .sort((a, b) => a.start_minute - b.start_minute)
    .map((segment) => ({
      startMin: segment.start_minute,
      endMin: segment.end_minute,
      slot: segment.slot,
      price: segment.price_inr_per_kwh,
      label: `${SLOT_NAMES[segment.slot]}, ₹${segment.price_inr_per_kwh.toFixed(2)} per kWh`,
    }));
}

export function doneHeat(heat: HeatDto): StripHeat {
  const number = heatNumber(heat.id);
  return {
    label: `H${number}`,
    number,
    furnace: heat.furnace,
    alloy: heat.alloy,
    tonnes: heat.liquid_t,
    startTs: heat.start_ts,
    meltMin: heat.melt_min,
    holdMin: heat.hold_min,
    kwhPerT: heat.kwh_per_t,
    planned: false,
  };
}

export function plannedHeat(heat: PlannedHeatDto): StripHeat {
  return {
    label: `H${heat.heat_no}`,
    number: heat.heat_no,
    furnace: heat.furnace,
    alloy: heat.alloy,
    tonnes: heat.charge_t,
    startTs: heat.start_ts,
    meltMin: heat.melt_slots * PLAN_SLOT_MINUTES,
    holdMin: heat.hold_slots * PLAN_SLOT_MINUTES,
    kwhPerT: null,
    planned: true,
  };
}

/**
 * The heats that ran during the day, including one that started the evening before or tapped
 * after midnight. The heats API lists heats by when they tapped, so ask it for a longer span.
 */
export function heatsOnDay(heats: HeatDto[], dayStartTs: number): HeatDto[] {
  return heats.filter(
    (heat) => heat.start_ts < dayStartTs + DAY_MINUTES * 60 && heat.tap_ts > dayStartTs,
  );
}

/**
 * The day's heats: those that ran, then the approved plan's heats that have not run and are not
 * over yet (one running now has no tap record until it ends, so it shows as planned).
 */
export function stripHeats(
  done: HeatDto[],
  plan: PlannedHeatDto[] | null,
  nowTs: number,
): StripHeat[] {
  const toCome = (plan ?? [])
    .map(plannedHeat)
    .filter(
      (heat) =>
        endTs(heat) > nowTs &&
        !done.some(
          (ran) =>
            ran.furnace === heat.furnace &&
            Math.abs(ran.start_ts - heat.startTs) <= SAME_HEAT_SECONDS,
        ),
    );
  return [...done.map(doneHeat), ...toCome].sort((a, b) => a.startTs - b.startTs);
}

export function heatBlocks(heats: StripHeat[], dayStartTs: number): Block[] {
  return heats.map((heat) => {
    // A heat across midnight is cut at the edge of the day; the other day shows the rest.
    const startMin = (heat.startTs - dayStartTs) / 60;
    const clip = (minute: number) => Math.min(Math.max(minute, 0), DAY_MINUTES);
    return {
      lane: laneOf(heat.furnace),
      x0Min: clip(startMin),
      meltEndMin: clip(startMin + heat.meltMin),
      x1Min: clip(startMin + heat.meltMin + heat.holdMin),
      planned: heat.planned,
      label: heat.label,
      heat,
    };
  });
}

/**
 * "Today: 7 heats done (2 in peak hours, 4 in solar hours, 1 in normal hours). 4 heats planned."
 * A heat counts in the tariff hours where the middle of its melting falls, since melting draws
 * most of its energy, and on that day only, so a heat across midnight is counted once.
 */
export function stripSummary(
  heats: StripHeat[],
  segments: Segment[],
  nowTs: number,
  dayStartTs: number,
  dayLabel = "Today",
): string {
  const counted = heats.filter((heat) => {
    const middleTs = meltMiddleTs(heat);
    return middleTs >= dayStartTs && middleTs < dayStartTs + DAY_MINUTES * 60;
  });
  const done = counted.filter((heat) => !heat.planned);
  const toCome = counted.filter((heat) => heat.planned && endTs(heat) > nowTs);
  if (done.length === 0 && toCome.length === 0) return `${dayLabel}: no heats yet.`;

  let text =
    done.length === 0
      ? `${dayLabel}: no heats done yet.`
      : `${dayLabel}: ${count(done.length)} done`;
  if (done.length > 0) text += `${bySlotText(done, segments)}.`;
  if (toCome.length > 0) text += ` ${count(toCome.length)} planned.`;
  return text;
}

/** "Proposed plan: 11 heats (1 in peak hours, 9 in solar hours, 1 in normal hours)." */
export function planSummary(label: string, heats: StripHeat[], segments: Segment[]): string {
  if (heats.length === 0) return `${label}: no heats.`;
  return `${label}: ${count(heats.length)}${bySlotText(heats, segments)}.`;
}

/** " (2 in peak hours, 4 in solar hours)", by where the middle of each heat's melting falls. */
function bySlotText(heats: StripHeat[], segments: Segment[]): string {
  const parts = SUMMARY_SLOTS.map((slot) => ({
    slot,
    heats: heats.filter((heat) => slotOf(meltMiddleMinute(heat), segments) === slot).length,
  }))
    .filter(({ heats: inSlot }) => inSlot > 0)
    .map(({ slot, heats: inSlot }) => `${inSlot} in ${slot} hours`);
  return parts.length > 0 ? ` (${parts.join(", ")})` : "";
}

/** "Heat 3 on furnace 1. SG iron, 0.98 t. Melting 52 minutes, holding 15 minutes. ..." */
export function heatDescription(heat: StripHeat): string {
  const alloy = heat.alloy === "sg" ? "SG iron" : "Grey iron";
  const kind = heat.planned ? "Planned heat" : "Heat";
  const energy = heat.kwhPerT === null ? "" : ` ${Math.round(heat.kwhPerT)} kWh per tonne.`;
  return (
    `${kind} ${heat.number} on furnace ${laneOf(heat.furnace) + 1}. ${alloy}, ` +
    `${heat.tonnes.toFixed(2)} t. Melting ${heat.meltMin} minutes, holding ${heat.holdMin} ` +
    `minutes.${energy}`
  );
}

export function slotOf(minute: number, segments: Segment[]): TariffSlot {
  return segmentAt(minute, segments)?.slot ?? "normal";
}

/** The tariff segment that holds a minute of the day. */
export function segmentAt(minute: number, segments: Segment[]): Segment | undefined {
  return segments.find((s) => s.startMin <= minute && minute < s.endMin);
}

function endTs(heat: StripHeat): number {
  return heat.startTs + (heat.meltMin + heat.holdMin) * 60;
}

function meltMiddleTs(heat: StripHeat): number {
  return heat.startTs + (heat.meltMin * 60) / 2;
}

function meltMiddleMinute(heat: StripHeat): number {
  return plantMinuteOfDay(meltMiddleTs(heat));
}

function count(heats: number): string {
  return heats === 1 ? "1 heat" : `${heats} heats`;
}

function heatNumber(id: string): number {
  const match = /H(\d+)$/.exec(id);
  if (match === null) throw new Error(`Heat id ${id} does not end with a heat number.`);
  return Number(match[1]);
}

/** Furnaces are F1 and F2 (config/plant.yaml); each has its own lane, F1 on top. */
function laneOf(furnace: string): number {
  const match = /^F(\d+)$/.exec(furnace);
  if (match === null) throw new Error(`Furnace code ${furnace} is not like F1.`);
  return Number(match[1]) - 1;
}
