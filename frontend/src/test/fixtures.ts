import type {
  AlertDto,
  AuditChainDto,
  CarbonReportDto,
  ChapterDto,
  ConstraintReportDto,
  DemandSummaryDto,
  HeatDto,
  KpiSummaryDto,
  MachineHealthDto,
  MotorHealthDayDto,
  MvDayDto,
  MvSummaryDto,
  PlannedHeatDto,
  PlantDto,
  RecommendationDetailDto,
  RecommendationDto,
  SchedulePlanDto,
  SimStatusDto,
  SolarOptionDto,
  TariffComparisonDto,
  TariffOptionDto,
  TariffSegmentDto,
  UpgradesDto,
} from "../api/types";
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
    tap_temp_c: 1520,
    scrap_grade: "mixed",
    superheat_kwh: 4.7,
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

// Day 66 (Wednesday 11 March 2026) at 14:35, in week 10.
export const SIM_DAY_66: SimStatusDto = {
  mode: "story",
  now_ts: NOW,
  day: 66,
  week: 10,
  phase: "improving",
  date: "2026-03-11",
  total_days: 112,
  landing_day: 66,
  chapters: [],
};

export const PLANT: PlantDto = {
  name: "Demo Foundry A",
  timezone: "Asia/Kolkata",
  demand_limit_kw: 1187,
  channels: [],
  motors: [],
  tariff_segments: PLANT_SEGMENTS,
  shifts: [],
  breaks: [],
};

// This week so far: from Monday 9 March (day 64) to the clock.
export const WEEK_KPIS: KpiSummaryDto = {
  period: "week",
  from_ts: DAY_START - 2 * 86_400,
  to_ts: NOW,
  liquid_t: 25,
  kwh_total: 20_900,
  sec_plant: 836,
  sec_furnace: 655,
  energy_per_good_t: 1340,
  cost_inr: 150_000,
  kg_co2: 15_200,
  reject_rate: 0.039,
  peak_share: 0.04,
};

// Day 88 with the APFC panel failed from 09:30: 14:15 is the day's highest block.
export const DEMAND_FAULT_DAY: DemandSummaryDto = {
  from_ts: DAY_START,
  to_ts: DAY_START + 86_400,
  power_factor: 0.906,
  max_kva: 1061,
  max_kva_ts: at(14 * 60 + 15),
  target_kva: 1000,
  alert_power_factor: 0.95,
  demand_charge_inr_per_kva_month: 400,
  days: [{ date: "2026-03-11", power_factor: 0.906, max_kva: 1061, max_kva_ts: at(14 * 60 + 15) }],
};

export const DEMAND_HEALTHY_WEEK: DemandSummaryDto = {
  from_ts: DAY_START - 6 * 86_400,
  to_ts: DAY_START + 86_400,
  power_factor: 0.99,
  max_kva: 968,
  max_kva_ts: at(11 * 60),
  target_kva: 1000,
  alert_power_factor: 0.95,
  demand_charge_inr_per_kva_month: 400,
  days: [
    { date: "2026-03-10", power_factor: 0.99, max_kva: 950, max_kva_ts: at(-13 * 60) },
    { date: "2026-03-11", power_factor: 0.99, max_kva: 968, max_kva_ts: at(11 * 60) },
  ],
};

export const MV_DAY: MvDayDto = {
  date: "2026-03-10",
  state: "holds",
  reasons: [],
  output_ratio: 1,
  reject_rate: 0.039,
  reject_reference: 0.039,
  adjusted_baseline_kwh: 10_000,
  actual_kwh: 9000,
  avoided_kwh: 1000,
  energy_saving_inr: 7500,
  tod_saving_inr: 3000,
  kg_co2_avoided: 727,
  counted: true,
};

export const MV_SUMMARY: MvSummaryDto = {
  first_date: "2026-02-02",
  last_date: "2026-03-10",
  verified_days: 37,
  counted_days: 35,
  avoided_kwh: 30_000,
  energy_saving_inr: 225_000,
  tod_saving_inr: 115_000,
  kg_co2_avoided: 21_810,
  guardrail: { date: "2026-03-10", state: "holds", reasons: [] },
  model_quality: { r2: 0.99, cv_rmse: 0.024, nmbe: -0.008, days: 7 },
};

export const CARBON_REPORT: CarbonReportDto = {
  from_date: "2026-03-01",
  to_date: "2026-03-31",
  kwh: 210_000,
  liquid_t: 231.4,
  good_t: 144.4,
  diesel_litres: 0,
  scope1_kg: 0,
  scope2_kg: 152_670,
  kg_per_t: 659.8,
  emission_kg_per_kwh: 0.727,
  diesel_kg_per_litre: 2.68,
  weeks: [
    { week: 1, from_date: "2026-01-05", kg_per_t: 678.4 },
    { week: 2, from_date: "2026-01-12", kg_per_t: 676.1 },
    { week: 10, from_date: "2026-03-09", kg_per_t: 612.5 },
  ],
  products: [
    {
      alloy: "grey",
      heats: 140,
      liquid_t: 138.8,
      good_t: 86.6,
      melting_kwh: 85_000,
      shared_kwh: 40_000,
      scope1_kg: 0,
      scope2_kg: 90_875,
      kg_per_good_t: 1049.4,
      kwh_per_good_t: 1443.4,
    },
    {
      alloy: "sg",
      heats: 95,
      liquid_t: 92.6,
      good_t: 57.8,
      melting_kwh: 59_000,
      shared_kwh: 26_000,
      scope1_kg: 0,
      scope2_kg: 61_795,
      kg_per_good_t: 1069.1,
      kwh_per_good_t: 1470.6,
    },
  ],
};

export const AUDIT_CHAIN: AuditChainDto = { events: 1234, intact: true };

export function recommendation(id: number, title: string, inrPerDay: number): RecommendationDto {
  return {
    id,
    action_code: "A10",
    title,
    target: null,
    source_type: "health",
    source_id: null,
    approval_level: "approve",
    expected_kwh_per_day: 0,
    expected_inr_per_day: inrPerDay,
    created_ts: DAY_START,
    status: "proposed",
  };
}

export function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

type Handler = (init: RequestInit | undefined) => Promise<Response>;

/**
 * Answers fetch() from tables of path prefixes (the longest match wins): `routes` give JSON
 * bodies, `handlers` get the request's init, so they can answer GET and POST differently.
 * Anything else is a 404.
 */
export function stubApi(routes: Record<string, unknown>, handlers: Record<string, Handler> = {}) {
  return (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const url = String(input);
    const longest = (prefixes: string[]) =>
      prefixes.filter((prefix) => url.startsWith(prefix)).sort((a, b) => b.length - a.length)[0];
    const handler = longest(Object.keys(handlers));
    const route = longest(Object.keys(routes));
    if (handler !== undefined && (route === undefined || handler.length >= route.length)) {
      return handlers[handler](init);
    }
    if (route === undefined) return Promise.resolve(jsonResponse({ message: "Not found." }, 404));
    return Promise.resolve(jsonResponse(routes[route]));
  };
}

// Live mode on day 29 at 10:30, when the first improvements are proposed.
export const SIM_LIVE_DAY_29: SimStatusDto = {
  ...SIM_DAY_66,
  mode: "live",
  now_ts: DAY_START - 37 * 86_400 + 10.5 * 3600,
  day: 29,
  week: 5,
  date: "2026-02-02",
};

export const ALL_CHECKS_PASS: ConstraintReportDto = {
  passed: true,
  results: [
    {
      name: "chemistry_and_tap_temperature",
      passed: true,
      message: "Chemistry and tapping temperature stay within specification.",
    },
    {
      name: "due_dates_and_shift_plan",
      passed: true,
      message: "Every order still meets its due date.",
    },
  ],
};

export function recommendationDetail(
  overrides: Partial<RecommendationDetailDto> = {},
): RecommendationDetailDto {
  return {
    ...recommendation(3, "Set a furnace holding-time target", 3300),
    action_code: "A3",
    source_type: "waste_event",
    source_id: 75,
    expected_kwh_per_day: 440,
    params: { hold_target_min: 15 },
    evidence: { mean_hold_min: 31.2, target_min: 15, heats: 66, lowest_score: -0.2 },
    constraint_report: ALL_CHECKS_PASS,
    history: [
      {
        id: 1,
        ts_sim: SIM_LIVE_DAY_29.now_ts - 3600,
        ts_wall: SIM_LIVE_DAY_29.now_ts - 3600,
        entity_type: "recommendation",
        entity_id: 3,
        event_type: "status_changed",
        actor_role: "system",
        actor_name: "UrjaNetra",
        payload: { status: "proposed" },
      },
    ],
    ...overrides,
  };
}

// Live mode on Wednesday 4 February (day 31) at 19:00, after Thursday's plan was made.
export const SIM_LIVE_DAY_31_EVENING: SimStatusDto = {
  ...SIM_DAY_66,
  mode: "live",
  now_ts: DAY_START - 35 * 86_400 + 19 * 3600,
  day: 31,
  week: 5,
  date: "2026-02-04",
};

const THURSDAY = DAY_START - 34 * 86_400;

function plannedAt(no: number, furnace: string, startMinute: number): PlannedHeatDto {
  return {
    heat_no: no,
    furnace,
    alloy: "grey",
    charge_t: 1,
    start_ts: THURSDAY + startMinute * 60,
    start_slot: startMinute / 15,
    melt_slots: 4,
    hold_slots: 1,
  };
}

export function schedulePlan(overrides: Partial<SchedulePlanDto> = {}): SchedulePlanDto {
  return {
    plan_date: "2026-02-05",
    day: 32,
    status: "optimal",
    explanation: null,
    created_ts: SIM_LIVE_DAY_31_EVENING.now_ts - 3600,
    plan_cost_inr: 45_595.1,
    habit_cost_inr: 50_265.9,
    heats: [plannedAt(1, "F1", 540), plannedAt(2, "F2", 600), plannedAt(3, "F1", 660)],
    habit_heats: [plannedAt(1, "F1", 390), plannedAt(2, "F2", 720), plannedAt(3, "F1", 1110)],
    shares: { peak: 0.04, solar: 0.62, normal: 0.34 },
    habit_shares: { peak: 0.277, solar: 0.35, normal: 0.373 },
    margins: [
      { limit: "demand_limit_kw", value: 1187, smallest_margin: 163.7, at_slot: 43 },
      { limit: "mould_store_t", value: 3, smallest_margin: 0.42, at_slot: 40 },
      { limit: "crew_shift_A", value: 5, smallest_margin: 0, at_slot: 24 },
    ],
    kw_by_slot: [],
    recommendation_id: 50,
    recommendation_status: "proposed",
    demand_response: null,
    ...overrides,
  };
}

export const UPGRADES: UpgradesDto = {
  from_date: "2026-02-11",
  to_date: "2026-03-10",
  days: 28,
  retrofits: [
    {
      code: "U1",
      name: "Variable-speed drive on the air compressor",
      measured_kwh_per_year: 145_943,
      saving_kwh_per_year: 29_189,
      saving_inr_per_year: 216_862,
      cost_inr: 250_000,
      payback_years: 1.153,
    },
    {
      code: "U4",
      name: "LED lighting in the shed",
      measured_kwh_per_year: 58_460,
      saving_kwh_per_year: 20_461,
      saving_inr_per_year: 155_740,
      cost_inr: 120_000,
      payback_years: 0.77,
    },
  ],
  solar: { kwh_per_kwp_per_day: 4.5, cost_inr_per_kwp: 40_000 },
  battery: { cost_inr_per_kwh: 20_000, round_trip_efficiency: 0.9, max_c_rate: 0.5 },
};

export const SOLAR_OPTION: SolarOptionDto = {
  from_date: "2026-02-11",
  to_date: "2026-03-10",
  kwp: 200,
  battery_kwh: 0,
  grid_kwh_before: 197_145,
  grid_kwh_after: 172_100,
  cost_inr_before: 1_352_929,
  cost_inr_after: 1_203_000,
  solar_kwh: 25_204,
  solar_used_kwh: 25_045,
  battery_discharged_kwh: 0,
  peak_kwh_before: 19_099,
  peak_kwh_after: 18_700,
  max_kw_before: 1127.5,
  max_kw_after: 1120.1,
  saving_inr_per_year: 1_954_000,
  investment_inr: 8_000_000,
  payback_years: 4.09,
  co2_t_per_year: 237.6,
};

export const TARIFF_OPTIONS: TariffOptionDto[] = [
  {
    id: "model",
    name: "Model plant",
    source: "The hours assumed for the simulated plant (PRD.md section 7.2).",
    segments: [],
  },
  {
    id: "odisha",
    name: "Odisha",
    source: "OERC tariff order for FY 2026-27.",
    segments: [
      { slot: "normal", start_minute: 0, end_minute: 480, price_inr_per_kwh: 7.5 },
      { slot: "solar", start_minute: 480, end_minute: 960, price_inr_per_kwh: 6 },
      { slot: "normal", start_minute: 960, end_minute: 1080, price_inr_per_kwh: 7.5 },
      { slot: "peak", start_minute: 1080, end_minute: 1440, price_inr_per_kwh: 9 },
    ],
  },
];

export const ODISHA_COMPARISON: TariffComparisonDto = {
  plan_date: "2026-02-05",
  tariff_id: "odisha",
  name: "Odisha",
  plan: { status: "optimal", cost_inr: 44_100, shares: { peak: 0, solar: 0.71, normal: 0.29 } },
  habit: {
    status: "feasible",
    cost_inr: 48_000,
    shares: { peak: 0.32, solar: 0.4, normal: 0.28 },
  },
  demand_response: null,
};

export function machine(
  state: MotorHealthDayDto["state"],
  overrides: Partial<MotorHealthDayDto> = {},
): MachineHealthDto {
  const latest: MotorHealthDayDto = {
    date: "2026-03-10",
    score: state === "learning" ? null : state === "healthy" ? 92 : 48,
    state,
    days_to_alarm: state === "warning" ? 9.4 : null,
    vib_median_mm_s: state === "warning" ? 3.1 : 1.8,
    ...overrides,
  };
  return {
    motor_id: "M-SAND",
    name: "Sand mixer motor",
    channel: "SAND",
    warn_mm_s: 2.8,
    alarm_mm_s: 4.5,
    latest,
    history: [latest],
  };
}

// The demo chapters as the seeded story sends them (DESIGN.md section 9).
export const CHAPTERS: ChapterDto[] = [
  { day: 1, title: "The kit is installed and baseline learning starts.", screen: "/overview" },
  { day: 7, title: "The compressor was left on all Sunday.", screen: "/energy" },
  { day: 29, title: "Improvement starts.", screen: "/approvals" },
  { day: 32, title: "The first Time-of-Day melting plan.", screen: "/melting-plan" },
  { day: 38, title: "A new air leak is found.", screen: "/approvals" },
  { day: 49, title: "The sand plant was left on and is switched off.", screen: "/energy" },
  { day: 66, title: "A bearing warning on the sand mixer motor.", screen: "/machines" },
  { day: 82, title: "The guardrail catches a rise in rejects.", screen: "/savings" },
  { day: 112, title: "The verified-savings report.", screen: "/reports/savings" },
];

/** An alert as sent; by default the supervisor's approval message on day 29. */
export function alertMessage(id: number, overrides: Partial<AlertDto> = {}): AlertDto {
  return {
    id,
    alert_type: "recommendation_for_approval",
    recipient_role: "supervisor",
    sent_language: "en",
    language: "en",
    body:
      "Recommendation: set a furnace holding-time target of 15 minutes. " +
      "Reply 1 to approve, 2 to reject, 3 to decide later.",
    sent_ts: SIM_LIVE_DAY_29.now_ts - 1800,
    recommendation_id: 3,
    recommendation_status: "proposed",
    waste_event_id: null,
    reply_kind: "approval",
    reply_code: null,
    reply_ts: null,
    ...overrides,
  };
}
