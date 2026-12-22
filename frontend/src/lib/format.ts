// Every time on screen is plant time, whatever the viewer's own time zone.
export const PLANT_TIME_ZONE = "Asia/Kolkata";

const DAY_SECONDS = 86_400;
const PLANT_UTC_OFFSET_SECONDS = 5.5 * 3600;
const LAKH = 100_000;
const CRORE = 10_000_000;

const inr = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 0,
});
const indianNumber = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });
const oneDecimal = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 1 });
const plantTime = new Intl.DateTimeFormat("en-GB", {
  timeZone: PLANT_TIME_ZONE,
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});
const plantDate = new Intl.DateTimeFormat("en-GB", {
  timeZone: PLANT_TIME_ZONE,
  weekday: "long",
  day: "numeric",
  month: "long",
});

/** Rupees with Indian digit grouping: ₹3,40,000. */
/** A whole number whose unit stands somewhere else, such as under it. */
export function formatNumber(value: number): string {
  return indianNumber.format(value);
}

export function formatInr(value: number): string {
  return inr.format(value);
}

/** Large rupee amounts in lakh and crore, as the owner reads them: ₹4.8 lakh, ₹450 crore. */
export function formatInrCompact(value: number): string {
  const size = Math.abs(value);
  if (size >= CRORE) return `₹${oneDecimal.format(value / CRORE)} crore`;
  if (size >= LAKH) return `₹${oneDecimal.format(value / LAKH)} lakh`;
  return formatInr(value);
}

export function formatKwh(value: number): string {
  return `${indianNumber.format(value)} kWh`;
}

export function formatKw(value: number): string {
  return `${indianNumber.format(value)} kW`;
}

/** Energy per tonne (SEC); a shift or day with no tonnes has no SEC. */
export function formatSec(value: number | null): string {
  return value === null ? "No production" : `${indianNumber.format(value)} kWh/t`;
}

/** A fraction as a percentage with one fixed decimal, so columns line up: 9.8%. */
export function formatPct(fraction: number): string {
  return `${(fraction * 100).toFixed(1)}%`;
}

/** 24-hour plant time for a Unix timestamp in seconds: 14:35. */
export function formatPlantTime(ts: number): string {
  return plantTime.format(ts * 1000);
}

/** The plant's calendar date for a Unix timestamp in seconds: Wednesday 11 March. */
export function formatPlantDate(ts: number): string {
  return plantDate.format(ts * 1000);
}

export function formatSimDay(day: number, total: number): string {
  return `Day ${day} of ${total}`;
}

/**
 * The simulated time on the simulated day `isoDate`. A clock at the end of a day sits on the
 * next midnight, which is shown as 24:00 on that day.
 */
export function formatSimTime(isoDate: string, nowTs: number): string {
  return nowTs - plantMidnight(isoDate) >= DAY_SECONDS ? "24:00" : formatPlantTime(nowTs);
}

/** The top bar's clock: "Day 66 of 112, Wednesday 11 March, 14:35". */
export function formatSimClock(
  day: number,
  totalDays: number,
  isoDate: string,
  nowTs: number,
): string {
  const date = formatPlantDate(plantMidnight(isoDate));
  return `${formatSimDay(day, totalDays)}, ${date}, ${formatSimTime(isoDate, nowTs)}`;
}

/** Unix seconds at the plant's midnight starting `isoDate` (YYYY-MM-DD). */
export function plantMidnight(isoDate: string): number {
  // India has one fixed offset all year, so the plant's midnight is always +05:30.
  return Date.parse(`${isoDate}T00:00:00+05:30`) / 1000;
}

/** The plant's calendar date (YYYY-MM-DD) for a Unix timestamp in seconds. */
export function plantIsoDate(ts: number): string {
  return new Date((ts + PLANT_UTC_OFFSET_SECONDS) * 1000).toISOString().slice(0, 10);
}

/** Minutes since the plant's midnight for a Unix timestamp in seconds (0-1439). */
export function plantMinuteOfDay(ts: number): number {
  return Math.floor((((ts + PLANT_UTC_OFFSET_SECONDS) % DAY_SECONDS) + DAY_SECONDS) / 60) % 1440;
}
