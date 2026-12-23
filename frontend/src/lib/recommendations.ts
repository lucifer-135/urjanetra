// Words for recommendations on the Approvals page: tabs, status words, categories, evidence
// and the limits checked (DESIGN.md sections 8.4 and 11).
import type {
  AuditEventDto,
  PlantDto,
  RecommendationDetailDto,
  RecommendationDto,
} from "../api/types";
import { formatInr, formatKwh, formatPct } from "./format";

export type RecStatus = RecommendationDto["status"];
export type ApprovalTab = "waiting" | "postponed" | "decided";

// Kilograms of CO2 per kWh from the grid, as in PRD.md (CEA emission factor).
const KG_CO2_PER_KWH = 0.727;

export const TAB_NAMES: Record<ApprovalTab, string> = {
  waiting: "Waiting",
  postponed: "Postponed",
  decided: "Decided",
};

export const STATUS_WORDS: Record<RecStatus, string> = {
  new: "New",
  proposed: "Waiting for approval",
  informed: "Sent for information",
  blocked: "Blocked by a limit",
  approved: "Approved",
  rejected: "Rejected",
  deferred: "Postponed",
  in_effect: "In effect",
  verified: "Holds",
  drifting: "Drifts",
  reverted: "Reverted",
};

// What each action changes, shown beside its title in the list.
const ACTION_CATEGORIES: Record<string, string> = {
  A1: "Maintenance",
  A2: "Auxiliary loads",
  A3: "Furnace practice",
  A4: "Furnace practice",
  A5: "Furnace practice",
  A6: "Schedule",
  A7: "Auxiliary loads",
  A8: "Auxiliary loads",
  A9: "Auxiliary loads",
  A10: "Maintenance",
  A11: "Revert",
  A12: "Maintenance",
};

const CHECK_LABELS: Record<string, string> = {
  chemistry_and_tap_temperature: "Chemistry and tapping temperature",
  due_dates_and_shift_plan: "Due dates and shift plan",
  demand_limit_and_capacity: "Demand limit and furnace capacity",
  safety_interlocks: "Safety interlocks",
};

type Measure = { label: string; format: (value: number) => string };

const minutes = (value: number) => `${Math.round(value)} minutes`;
const kw = (value: number) => `${Math.round(value)} kW`;
const tonnes = (value: number) => `${value.toFixed(2)} t`;
const count = (value: number) => String(Math.round(value));
// "69 days" alone is hard to picture; two weeks and more also read in weeks.
const daysAndWeeks = (value: number) => {
  const days = Math.round(value);
  return days < 14 ? `${days} days` : `${days} days, about ${Math.round(days / 7)} weeks`;
};

// The evidence a rule or model attaches, in the order shown. Internal values (scores, slot
// counts, timestamps) are left out.
const EVIDENCE: Record<string, Measure> = {
  mean_hold_min: { label: "Average holding time", format: minutes },
  limit_min: { label: "Holding time counted as long", format: minutes },
  share_above_limit: { label: "Heats above that limit", format: formatPct },
  target_min: { label: "Suggested holding-time target", format: minutes },
  mean_lid_open_min: { label: "Average lid-open time", format: minutes },
  mean_charge_t: { label: "Average charge", format: tonnes },
  share_partial: { label: "Heats with a partial charge", format: formatPct },
  extra_heats: { label: "Extra heats from partial charges", format: count },
  heats: { label: "Heats looked at", format: count },
  peak_share: { label: "Share of furnace energy in peak hours", format: formatPct },
  habit_peak_share: { label: "Peak-hour share in the usual pattern", format: formatPct },
  solar_share: { label: "Share of furnace energy in solar hours", format: formatPct },
  peak_kwh: { label: "Furnace energy in peak hours", format: formatKwh },
  habit_cost_inr: { label: "Energy cost of the usual pattern", format: formatInr },
  plan_cost_inr: { label: "Energy cost of the plan", format: formatInr },
  leak_kw: { label: "Air leakage", format: kw },
  leak_share: { label: "Share of compressed air lost to leaks", format: formatPct },
  production_kw: { label: "Compressor load in production", format: kw },
  extra_kw: { label: "Load above normal", format: kw },
  expected_kw: { label: "Normal load", format: kw },
  kw: { label: "Load while nothing was produced", format: kw },
  kwh: { label: "Energy while nothing was produced", format: formatKwh },
  minutes: { label: "Time running without production", format: minutes },
  sand_kwh_per_day: { label: "Sand plant energy per day", format: formatKwh },
  fett_kwh_per_day: { label: "Fettling energy per day", format: formatKwh },
  full_power_kw: { label: "Cooling pump load", format: kw },
  standby_minutes: { label: "Time with both furnaces off", format: minutes },
  lighting_kw: { label: "Lighting load", format: kw },
  daylight_kw: { label: "Lighting load in daylight", format: kw },
  night_kw: { label: "Lighting load at night", format: kw },
  health_score: { label: "Health score", format: count },
  vib_median_mm_s: { label: "Vibration (median)", format: (value) => `${value.toFixed(1)} mm/s` },
  days_to_alarm: { label: "Time until the alarm level", format: daysAndWeeks },
  reject_rate: { label: "Rejection rate", format: formatPct },
  reject_reference: { label: "Usual rejection rate", format: formatPct },
  output_ratio: { label: "Output against plan", format: formatPct },
  window_days: { label: "Working days checked", format: count },
  changed_on_day: { label: "Change made on day", format: count },
  power_factor: { label: "Power factor at the incomer", format: (value) => value.toFixed(2) },
  target_power_factor: {
    label: "Power factor the APFC panel holds",
    format: (value) => value.toFixed(2),
  },
  extra_kvah_per_day: {
    label: "Extra kVAh billed per day",
    format: (value) => `${Math.round(value).toLocaleString("en-IN")} kVAh`,
  },
  loaded_minutes: { label: "Loaded minutes checked", format: minutes },
};

const SETTINGS: Record<string, Measure> = {
  hold_target_min: { label: "Holding-time target", format: minutes },
  pumps_running_min: { label: "Pumps that keep running", format: count },
};

export function tabOf(status: RecStatus): ApprovalTab {
  if (status === "proposed" || status === "blocked") return "waiting";
  if (status === "deferred") return "postponed";
  return "decided";
}

/** The tab's recommendations, most valuable first. */
export function byTab(recs: RecommendationDto[], tab: ApprovalTab): RecommendationDto[] {
  return recs
    .filter((rec) => tabOf(rec.status) === tab)
    .sort((a, b) => b.expected_inr_per_day - a.expected_inr_per_day);
}

export function categoryOf(actionCode: string): string {
  return ACTION_CATEGORIES[actionCode] ?? "Other";
}

export function checkLabel(name: string): string {
  return CHECK_LABELS[name] ?? name.replaceAll("_", " ");
}

export function evidenceItems(evidence: Record<string, number>) {
  return described(evidence, EVIDENCE);
}

export function settingItems(params: Record<string, number>) {
  return described(params, SETTINGS);
}

function described(values: Record<string, number>, measures: Record<string, Measure>) {
  return Object.entries(measures)
    .filter(([key]) => key in values)
    .map(([key, measure]) => ({ key, label: measure.label, value: measure.format(values[key]) }));
}

// The screen that shows the evidence for each action as it is now.
const EVIDENCE_SCREENS: Record<string, string> = {
  A3: "/furnace",
  A4: "/furnace",
  A5: "/furnace",
  A6: "/melting-plan",
  A10: "/machines",
  A11: "/savings",
};

/** Where to see what a recommendation is about; every other action is a load on Energy. */
export function evidenceScreen(actionCode: string): string {
  return EVIDENCE_SCREENS[actionCode] ?? "/energy";
}

/** When the evidence was last measured: at the recommendation, or at a later update of it. */
export function measuredAt(rec: RecommendationDetailDto): number {
  const update = rec.history.findLast((event) => event.event_type === "evidence_updated");
  return update?.ts_sim ?? rec.created_ts;
}

/** What the money figure of a recommendation leaves out, in one sentence. */
export function expectedEffect(rec: RecommendationDto): string {
  if (rec.expected_kwh_per_day > 0) {
    const co2 = Math.round(rec.expected_kwh_per_day * KG_CO2_PER_KWH);
    return (
      `About ${formatKwh(rec.expected_kwh_per_day)} and ${co2.toLocaleString("en-IN")} kg CO₂ ` +
      "less each day."
    );
  }
  if (rec.action_code === "A12" && rec.expected_inr_per_day > 0) {
    // A repaired APFC panel raises the power factor: fewer kVAh billed, the same kWh used.
    return "The machines use the same energy, but the bill counts fewer kVAh.";
  }
  if (rec.expected_inr_per_day > 0) {
    // Moving melting to cheaper hours saves money, not energy.
    return "The same energy in cheaper hours, so the cost falls and the energy does not.";
  }
  return "No energy saving is expected from this change.";
}

/** How a change is decided when the supervisor does not have to approve it each time. */
export function whoDecides(level: "inform" | "auto"): string {
  return level === "auto"
    ? "The supervisor approves this once, and it then runs every time it is needed."
    : "For information: the operator is told what to do.";
}

/** What an audit event did, in the status words of the interface. */
export function eventDescription(event: AuditEventDto): string {
  if (event.event_type === "created") return "Recommended";
  if (event.event_type === "evidence_updated") return "Evidence updated";
  const status = event.payload.status;
  if (event.event_type === "status_changed" && typeof status === "string" && isRecStatus(status)) {
    return STATUS_WORDS[status];
  }
  return event.event_type.replaceAll("_", " ");
}

export function isRecStatus(value: string): value is RecStatus {
  return value in STATUS_WORDS;
}

/**
 * "Sand mixer motor" for "M-SAND": a recommendation's target is a motor id or a meter channel
 * code, which means little to the people who read it. Unknown codes, or a plant not loaded yet,
 * fall back to the code.
 */
export function targetName(target: string, plant: PlantDto | undefined): string {
  const motor = plant?.motors.find((candidate) => candidate.id === target);
  if (motor !== undefined) return motor.name;
  return plant?.channels.find((channel) => channel.code === target)?.name ?? target;
}
