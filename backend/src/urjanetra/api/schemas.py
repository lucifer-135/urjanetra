"""Request and response models. The frontend's TypeScript types are generated from these."""

import datetime as dt
from typing import Literal

from pydantic import BaseModel, Field


class ErrorResponse(BaseModel):
    message: str


class HealthResponse(BaseModel):
    status: Literal["ok"]


class Chapter(BaseModel):
    day: int
    title: str
    # The dashboard screen where the event can be seen, as a path such as "/energy".
    screen: str


class SimStatus(BaseModel):
    mode: Literal["story", "live"]
    now_ts: int
    day: int
    week: int
    phase: Literal["learning", "improving"]
    date: dt.date
    total_days: int
    landing_day: int
    chapters: list[Chapter]


class SeekRequest(BaseModel):
    day: int
    # Plant time within the day; without it the clock moves to the end of that day.
    time: dt.time | None = None


class StepRequest(BaseModel):
    minutes: int = Field(gt=0, le=24 * 60)


class ModeRequest(BaseModel):
    mode: Literal["story", "live"]


class ChannelInfo(BaseModel):
    code: str
    name: str
    group: str
    derived: bool


class MotorInfo(BaseModel):
    id: str
    channel: str
    name: str
    warn_mm_s: float
    alarm_mm_s: float


class TariffSegmentInfo(BaseModel):
    slot: Literal["peak", "solar", "normal"]
    start_minute: int
    end_minute: int
    price_inr_per_kwh: float


class ShiftInfo(BaseModel):
    name: Literal["A", "B", "C"]
    start: str
    end: str


class BreakInfo(BaseModel):
    start: str
    minutes: int


class PlantInfo(BaseModel):
    name: str
    timezone: str
    demand_limit_kw: float
    channels: list[ChannelInfo]
    motors: list[MotorInfo]
    tariff_segments: list[TariffSegmentInfo]
    shifts: list[ShiftInfo]
    breaks: list[BreakInfo]


class EnergySeries(BaseModel):
    channel: str
    ts: list[int]
    kw: list[float]


class EnergySeriesResponse(BaseModel):
    resolution: Literal["1m", "15m", "1h"]
    from_ts: int
    to_ts: int
    series: list[EnergySeries]


class DemandDayInfo(BaseModel):
    date: dt.date
    # None on a day with no reactive power readings.
    power_factor: float | None
    max_kva: float | None
    max_kva_ts: int | None


class DemandSummaryInfo(BaseModel):
    """The incomer's power factor and highest 15-minute kVA demand over a range."""

    from_ts: int
    to_ts: int
    power_factor: float | None
    max_kva: float | None
    max_kva_ts: int | None
    target_kva: float
    alert_power_factor: float
    demand_charge_inr_per_kva_month: float
    days: list[DemandDayInfo]


class HeatInfo(BaseModel):
    id: str
    furnace: str
    alloy: Literal["grey", "sg"]
    charge_t: float
    liquid_t: float
    start_ts: int
    tap_ts: int
    melt_min: int
    hold_min: int
    lid_open_min: int
    kwh: float
    kwh_per_t: float
    tap_temp_c: float
    scrap_grade: Literal["clean", "mixed", "rusty"]
    # The melting energy spent heating the metal above the alloy's target temperature.
    superheat_kwh: float


class ShiftKpiRow(BaseModel):
    date: dt.date
    shift: Literal["A", "B", "C"]
    # Share of the shift's hours on working days: shift C on Saturday and Sunday is partly off.
    working: float
    liquid_t: float
    # Tonnes melted in the shift: each heat's tonnes split by its time in the furnace.
    melt_t: float
    moulding_t: float
    sg_share: float
    ambient_c: float
    good_t: float
    kwh_total: float
    kwh_furnace: float
    kwh_air: float
    kwh_sand_fettling: float
    kwh_pumps: float
    kwh_lighting_misc: float
    cost_inr: float
    kg_co2: float
    # None when there is nothing to divide by, for example SEC in a shift with no production.
    sec_plant: float | None
    sec_furnace: float | None
    energy_per_good_t: float | None
    reject_rate: float | None
    peak_share: float | None


class KpiSummaryResponse(BaseModel):
    period: Literal["today", "week", "month"]
    from_ts: int
    to_ts: int
    liquid_t: float
    kwh_total: float
    sec_plant: float | None
    sec_furnace: float | None
    energy_per_good_t: float | None
    cost_inr: float
    kg_co2: float
    reject_rate: float | None
    peak_share: float | None


class WasteEventInfo(BaseModel):
    id: int
    rule_code: str
    # None for rules about both furnaces, or about the sand plant and fettling together.
    channel: str | None
    start_ts: int
    detected_ts: int
    # None while the waste is still going on at the sim clock.
    end_ts: int | None
    # The expected saving per working day of acting on the event.
    kwh_per_day: float
    inr_per_day: float
    confidence: Literal["high", "medium"]
    evidence: dict[str, float]


class MotorHealthDay(BaseModel):
    date: dt.date
    score: float | None
    state: Literal["learning", "healthy", "watch", "warning", "alarm"]
    # None while the vibration is not rising.
    days_to_alarm: float | None
    vib_median_mm_s: float | None


class MachineHealthInfo(BaseModel):
    motor_id: str
    name: str
    channel: str
    warn_mm_s: float
    alarm_mm_s: float
    latest: MotorHealthDay | None
    # The last 14 days assessed, oldest first.
    history: list[MotorHealthDay]


class MachineSeries(BaseModel):
    motor_id: str
    ts: list[int]
    vib_mm_s: list[float]
    temp_c: list[float]
    # The motor's average power over the 10 minutes from each reading.
    kw: list[float]


RecStatusName = Literal[
    "new",
    "proposed",
    "informed",
    "blocked",
    "approved",
    "rejected",
    "deferred",
    "in_effect",
    "verified",
    "drifting",
    "reverted",
]


class RecommendationInfo(BaseModel):
    id: int
    action_code: str
    title: str
    target: str | None
    source_type: str
    source_id: int | None
    approval_level: Literal["inform", "approve", "auto"]
    expected_kwh_per_day: float
    expected_inr_per_day: float
    created_ts: int
    # The status at the sim clock (or `as_of`).
    status: RecStatusName


class CheckResultInfo(BaseModel):
    name: str
    passed: bool
    message: str


class ConstraintReportInfo(BaseModel):
    passed: bool
    results: list[CheckResultInfo]


class AuditEvent(BaseModel):
    id: int
    ts_sim: int
    ts_wall: int
    entity_type: str
    entity_id: int
    event_type: str
    actor_role: str
    actor_name: str
    payload: dict[str, object]


class RecommendationDetail(RecommendationInfo):
    params: dict[str, float]
    evidence: dict[str, float]
    constraint_report: ConstraintReportInfo
    history: list[AuditEvent]


class DecisionRequest(BaseModel):
    decision: Literal["approve", "reject", "later"]
    # Needed to reject.
    reason: str | None = None
    name: str = "Supervisor"


class DoneRequest(BaseModel):
    name: str = "Operator"


class AlertInfo(BaseModel):
    id: int
    alert_type: str
    recipient_role: str
    # The language the message was sent in, and the language `body` is rendered in.
    sent_language: Literal["en", "hi"]
    language: Literal["en", "hi"]
    body: str
    sent_ts: int
    recommendation_id: int | None
    # The recommendation's status by the clock. It can be decided on the dashboard, so a message
    # without a reply does not always wait for one.
    recommendation_status: RecStatusName | None
    waste_event_id: int | None
    # Which numbered replies the message takes.
    reply_kind: Literal["approval", "operator", "none"]
    reply_code: Literal["1", "2", "3"] | None
    reply_ts: int | None


class AlertReplyRequest(BaseModel):
    code: Literal["1", "2", "3"]
    # Needed with "2" on an approval message.
    reason: str | None = None


class AlertReplyResponse(BaseModel):
    outcome: Literal[
        "approved",
        "rejected",
        "deferred",
        "done",
        "cannot_do",
        "help_requested",
        "reason_needed",
        "already_decided",
    ]
    message: str


class WebhookReceipt(BaseModel):
    # Replies from test phones that were applied; other messages and repeats count as zero.
    replies: int


class PlannedHeatInfo(BaseModel):
    heat_no: int
    furnace: str
    alloy: Literal["grey", "sg"]
    charge_t: float
    start_ts: int
    start_slot: int
    melt_slots: int
    hold_slots: int


class TariffShares(BaseModel):
    peak: float
    solar: float
    normal: float


class MarginInfo(BaseModel):
    limit: str
    value: float
    smallest_margin: float
    at_slot: int


class DemandResponseInfo(BaseModel):
    """A DISCOM's request to keep the plant's load under a limit for some hours of the day."""

    code: str
    start_minute: int
    end_minute: int
    limit_kw: float
    reason: str


class TariffOptionInfo(BaseModel):
    """Time-of-Day hours that a day's melting plan can be compared under."""

    id: str
    name: str
    # Where the hours come from.
    source: str
    segments: list[TariffSegmentInfo]


class PlanOutcomeInfo(BaseModel):
    status: Literal["optimal", "feasible", "infeasible"]
    cost_inr: float
    shares: TariffShares


class TariffComparisonInfo(BaseModel):
    """A day's heats planned under another tariff's hours, and the usual pattern at its prices."""

    plan_date: dt.date
    tariff_id: str
    name: str
    plan: PlanOutcomeInfo
    habit: PlanOutcomeInfo
    demand_response: DemandResponseInfo | None


class SchedulePlanInfo(BaseModel):
    plan_date: dt.date
    day: int
    status: Literal["optimal", "feasible", "infeasible"]
    explanation: str | None
    created_ts: int
    plan_cost_inr: float
    habit_cost_inr: float
    heats: list[PlannedHeatInfo]
    # The plant's usual pattern for the same heats, for comparison.
    habit_heats: list[PlannedHeatInfo]
    shares: TariffShares
    habit_shares: TariffShares
    margins: list[MarginInfo]
    # Furnace power plus the auxiliary forecast in each 15-minute slot.
    kw_by_slot: list[float]
    recommendation_id: int | None
    recommendation_status: RecStatusName | None
    # Plans made before a request, or for a day without one, have none.
    demand_response: DemandResponseInfo | None


GuardrailStateName = Literal["checking", "holds", "drifts", "not_applicable"]


class MvDayInfo(BaseModel):
    """One production date's verification: plant totals over the load groups."""

    date: dt.date
    state: GuardrailStateName
    reasons: list[str]
    output_ratio: float
    reject_rate: float
    reject_reference: float
    adjusted_baseline_kwh: float
    actual_kwh: float
    avoided_kwh: float
    energy_saving_inr: float
    tod_saving_inr: float
    kg_co2_avoided: float
    # Whether the guardrail checks recorded by the sim clock let this day's savings count.
    counted: bool


class GuardrailInfo(BaseModel):
    date: dt.date
    state: GuardrailStateName
    reasons: list[str]


class ModelQuality(BaseModel):
    """Daily plant energy on held-out days 22-28, as predicted from days 1-21."""

    r2: float
    cv_rmse: float
    nmbe: float
    days: int


class MvSummary(BaseModel):
    first_date: dt.date | None
    last_date: dt.date | None
    verified_days: int
    counted_days: int
    # Totals over counted days only.
    avoided_kwh: float
    energy_saving_inr: float
    tod_saving_inr: float
    kg_co2_avoided: float
    guardrail: GuardrailInfo | None
    model_quality: ModelQuality | None


class AuditChain(BaseModel):
    events: int
    # Whether every event still links to the one before it and matches its own hash (F18).
    intact: bool


class CarbonWeekInfo(BaseModel):
    week: int
    from_date: dt.date
    # Scope 2 kg CO2 per tonne of liquid metal; None in a week without melting.
    kg_per_t: float | None


class ProductCarbonInfo(BaseModel):
    """One alloy's share of the period's emissions, per tonne of good castings."""

    alloy: Literal["grey", "sg"]
    heats: int
    liquid_t: float
    good_t: float
    # The furnace energy of the alloy's own heats.
    melting_kwh: float
    # Its share, by liquid metal, of the rest of the plant's energy.
    shared_kwh: float
    scope1_kg: float
    scope2_kg: float
    kg_per_good_t: float | None
    kwh_per_good_t: float | None


class CarbonReport(BaseModel):
    """A period's emissions, cut at the sim clock, and the weekly intensity of the story so far."""

    from_date: dt.date
    to_date: dt.date
    kwh: float
    liquid_t: float
    good_t: float
    diesel_litres: float
    scope1_kg: float
    scope2_kg: float
    # Both scopes per tonne of liquid metal; None when nothing was melted.
    kg_per_t: float | None
    emission_kg_per_kwh: float
    diesel_kg_per_litre: float
    weeks: list[CarbonWeekInfo]
    products: list[ProductCarbonInfo]


class RetrofitInfo(BaseModel):
    """An equipment upgrade, priced from its load group's measured energy."""

    code: str
    name: str
    measured_kwh_per_year: float
    saving_kwh_per_year: float
    saving_inr_per_year: float
    cost_inr: float
    payback_years: float | None


class SolarAssumptionsInfo(BaseModel):
    kwh_per_kwp_per_day: float
    cost_inr_per_kwp: float


class BatteryAssumptionsInfo(BaseModel):
    cost_inr_per_kwh: float
    round_trip_efficiency: float
    max_c_rate: float


class UpgradesInfo(BaseModel):
    """Retrofits priced from the last four weeks of meter data, and the solar assumptions."""

    from_date: dt.date
    to_date: dt.date
    days: int
    retrofits: list[RetrofitInfo]
    solar: SolarAssumptionsInfo
    battery: BatteryAssumptionsInfo


class SolarOptionInfo(BaseModel):
    """Rooftop solar and a battery replayed against the plant's own 15-minute load."""

    from_date: dt.date
    to_date: dt.date
    kwp: float
    battery_kwh: float
    grid_kwh_before: float
    grid_kwh_after: float
    cost_inr_before: float
    cost_inr_after: float
    solar_kwh: float
    solar_used_kwh: float
    battery_discharged_kwh: float
    peak_kwh_before: float
    peak_kwh_after: float
    max_kw_before: float
    max_kw_after: float
    saving_inr_per_year: float
    investment_inr: float
    # None when the option saves nothing.
    payback_years: float | None
    co2_t_per_year: float
