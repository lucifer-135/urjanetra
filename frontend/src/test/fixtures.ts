import type { HeatDto, PlannedHeatDto, TariffSegmentDto } from "../api/types";
import { doneHeat, plannedHeat, type StripHeat } from "../lib/dayStrip";

// Plant midnight on 11 March 2026 (day 66), and 14:35 that day.
export const DAY_START = Date.UTC(2026, 2, 10, 18, 30) / 1000;
export const at = (minute: number) => DAY_START + minute * 60;
export const NOW = at(14 * 60 + 35);

export const PLANT_SEGMENTS: TariffSegmentDto[] = [
  { slot: "normal", start_minute: 0, end_minute: 360, price_inr_per_kwh: 7.5 },
  { slot: "peak", start_minute: 360, end_minute: 540, price_inr_per_kwh: 9 },
  { slot: "solar", start_minute: 540, end_minute: 1020, price_inr_per_kwh: 6 },
  { slot: "normal", start_minute: 1020, end_minute: 1080, price_inr_per_kwh: 7.5 },
  { slot: "peak", start_minute: 1080, end_minute: 1320, price_inr_per_kwh: 9 },
  { slot: "normal", start_minute: 1320, end_minute: 1440, price_inr_per_kwh: 7.5 },
];

export function heat(
  no: number,
  furnace: string,
  startMinute: number,
  meltMin = 50,
  holdMin = 15,
): HeatDto {
  return {
    id: `D066-H${String(no).padStart(2, "0")}`,
    furnace,
    alloy: "sg",
    charge_t: 1,
    liquid_t: 0.98,
    start_ts: at(startMinute),
    tap_ts: at(startMinute + meltMin + holdMin),
    melt_min: meltMin,
    hold_min: holdMin,
    lid_open_min: 4,
    kwh: 639,
    kwh_per_t: 652,
    tap_temp_c: 1500,
  };
}

export function planned(no: number, furnace: string, startMinute: number): PlannedHeatDto {
  return {
    heat_no: no,
    furnace,
    alloy: "grey",
    charge_t: 1,
    start_ts: at(startMinute),
    start_slot: startMinute / 15,
    melt_slots: 4,
    hold_slots: 1,
  };
}

// Seven heats done by 14:35 (2 melting in peak hours, 4 in solar hours, 1 in normal hours)
// and four still to come.
export const STRIP_HEATS: StripHeat[] = [
  doneHeat(heat(1, "F1", 240)),
  doneHeat(heat(2, "F1", 370)),
  doneHeat(heat(3, "F2", 450)),
  doneHeat(heat(4, "F1", 570, 52, 15)),
  doneHeat(heat(5, "F2", 640)),
  doneHeat(heat(6, "F1", 720)),
  doneHeat(heat(7, "F2", 790)),
  plannedHeat(planned(8, "F1", 900)),
  plannedHeat(planned(9, "F2", 960)),
  plannedHeat(planned(10, "F1", 1035)),
  plannedHeat(planned(11, "F2", 1140)),
];
