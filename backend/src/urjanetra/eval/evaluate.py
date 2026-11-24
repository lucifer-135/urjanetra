"""Targets R1-R7 (PRD.md section 9) measured on the seeded story.

Only this package reads the answer key (`truth_label`) and compares the story with the
counterfactual run (DECISIONS.md D02). Everything here reads the databases; nothing writes.
"""

import json
from dataclasses import dataclass, field
from datetime import date
from importlib.metadata import version
from pathlib import Path

from sqlalchemy import Connection, func, select

from urjanetra.analytics.baseline import holdout_stats
from urjanetra.analytics.kpis import period_summary, shift_kpis
from urjanetra.analytics.mv import learn_mv_references
from urjanetra.domain.config import PlantConfig, TariffConfig, load_plant_config, load_tariff_config
from urjanetra.domain.power import apparent_kva
from urjanetra.domain.time import (
    LEARNING_DAYS,
    SIM_DAY_1,
    day_date,
    day_index,
    day_start_ts,
    is_working_day,
)
from urjanetra.runtime.clock import SimClock, get_state
from urjanetra.runtime.story import COUNTERFACTUAL_FILE, STORY_FILE
from urjanetra.sim.scenario import Scenario, load_scenario
from urjanetra.store.db import make_engine
from urjanetra.store.tables import (
    alert,
    channel,
    event_log,
    guardrail_day,
    interval_15min,
    motor_health,
    mv_day,
    recommendation,
    schedule_plan,
    shift_production,
    truth_label,
    waste_event,
)

HOUR = 3600
DAY = 86_400
FIRST_IMPROVEMENT_DAY = LEARNING_DAYS + 1
LAST_DAY = 112
WEEKS_5_TO_16 = 12
# R2: the losses must be recommended in the first 3 working days of week 5 (days 29-31).
RECOMMEND_BY_DAY = 31
# The working days before the improvement phase, whose true waste the first estimates describe.
ESTIMATE_TRUTH_DAYS = (22, 27)
ESTIMATE_TOLERANCE = 0.25
LOSS_RULES = {
    "L1": ("W-AIR-LEAK", "W-AIR-BREAK"),
    "L2": ("W-HOLD", "W-LID", "W-PART"),
    "L3": ("W-PEAK",),
    "L4": ("W-IDLE", "W-PUMP"),
    "L5": ("W-LIGHT",),
}
# Alerts that report a problem; plan approvals and work instructions follow from decisions.
DETECTION_ALERTS = (
    "left_running",
    "recommendation_for_approval",
    "power_factor_for_approval",
    "demand_warning",
    "machine_health_warning",
    "guardrail_drift",
)
E4_LIMIT_SECONDS = 30 * 60
E1_LIMIT_SECONDS = 8 * HOUR
E3_LIMIT_SECONDS = 14 * DAY
MAX_FALSE_ALERTS_PER_WEEK = 1.0
MIN_LEAD_DAYS = 7
HEALTHY_STATES = ("healthy", "watch")
MAX_PEAK_SHARE = 0.12
MAX_SOLVE_SECONDS = 20.0
MAX_VERIFIED_ERROR = 0.05
MAX_WORKING_DAYS_TO_DRIFT = 5
# R7 is measured on weeks 13-16.
HEADLINE_DAYS = (85, 112)
MIN_SEC_REDUCTION = 0.10
MIN_OUTPUT_RATIO = 0.98
MAX_REJECT_RISE = 0.005


@dataclass(frozen=True)
class TargetResult:
    id: str
    description: str
    value: float
    unit: str
    target: str
    passed: bool
    # The measurements behind the value, for the report.
    details: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class EvalResults:
    seed: int
    scenario: str
    code_version: str
    targets: list[TargetResult]


def evaluate(data_dir: Path) -> EvalResults:
    """Measure R1-R7 on `story.sqlite` and `counterfactual.sqlite` in `data_dir`."""
    for name in (STORY_FILE, COUNTERFACTUAL_FILE):
        if not (data_dir / name).exists():
            raise FileNotFoundError(f"{data_dir / name} does not exist; run `urjanetra seed` first")
    plant, tariff = load_plant_config(), load_tariff_config()
    story, counterfactual = (
        make_engine(data_dir / STORY_FILE),
        make_engine(data_dir / COUNTERFACTUAL_FILE),
    )
    try:
        with story.connect() as conn, counterfactual.connect() as cf_conn:
            seed, scenario_name = get_state(conn, "seed"), get_state(conn, "scenario")
            if seed is None or scenario_name is None:
                raise RuntimeError("the story database records no seed or scenario")
            if day_index(SimClock(conn).now() - 1) < LAST_DAY:
                raise RuntimeError(f"the story must be seeded for all {LAST_DAY} days")
            scenario = load_scenario(scenario_name)
            targets = [
                baseline_accuracy(conn, plant),
                detection(conn, plant),
                early_warning(conn, plant, scenario),
                melting_plans(conn, plant, tariff),
                verified_savings_accuracy(conn, cf_conn, plant),
                guardrail(conn),
                headline(conn),
            ]
    finally:
        story.dispose()
        counterfactual.dispose()
    return EvalResults(int(seed), scenario_name, version("urjanetra"), targets)


def baseline_accuracy(conn: Connection, plant: PlantConfig) -> TargetResult:
    """R1: daily plant energy on held-out days 22-28 from a baseline trained on days 1-21."""
    stats = holdout_stats(shift_kpis(conn, plant, 1, LEARNING_DAYS))
    return TargetResult(
        id="R1",
        description="Baseline model accuracy",
        value=100 * stats.cv_rmse,
        unit="% CV(RMSE)",
        target="CV(RMSE) at most 10% and NMBE within ±2% on held-out days 22–28",
        passed=stats.cv_rmse <= 0.10 and abs(stats.nmbe) <= 0.02,
        details={
            "cv_rmse_pct": 100 * stats.cv_rmse,
            "nmbe_pct": 100 * stats.nmbe,
            "r2": stats.r2,
            "held_out_days": float(stats.n),
        },
    )


def detection(conn: Connection, plant: PlantConfig) -> TargetResult:
    """R2: losses recommended early with a fair estimate, events found in time, few false
    alerts."""
    recommended_by = day_start_ts(RECOMMEND_BY_DAY + 1)
    estimates = _first_estimates(conn, day_start_ts(FIRST_IMPROVEMENT_DAY), recommended_by)
    truth = _true_loss_per_working_day(conn, *ESTIMATE_TRUTH_DAYS)
    details: dict[str, float] = {}
    losses_ok = True
    for loss, rules in LOSS_RULES.items():
        found = all(rule in estimates for rule in rules)
        estimate = sum(estimates.get(rule, 0.0) for rule in rules)
        error = estimate / truth[loss] - 1
        details[f"{loss}_recommended"] = float(found)
        details[f"{loss}_estimate_error_pct"] = 100 * error
        losses_ok = losses_ok and found and abs(error) <= ESTIMATE_TOLERANCE

    e4 = _detection_lag(conn, "E4", ("W-IDLE",))
    e1 = _detection_lag(conn, "E1", ("ANOMALY",))
    e3 = _e3_lag(conn, plant)
    false_alerts = _false_alerts(conn, plant)
    per_week = false_alerts / WEEKS_5_TO_16
    details |= {
        "e4_minutes": e4 / 60,
        "e1_hours": e1 / HOUR,
        "e3_days": e3 / DAY,
        "false_alerts": float(false_alerts),
    }
    passed = (
        losses_ok
        and e4 <= E4_LIMIT_SECONDS
        and e1 <= E1_LIMIT_SECONDS
        and e3 <= E3_LIMIT_SECONDS
        and per_week <= MAX_FALSE_ALERTS_PER_WEEK
    )
    return TargetResult(
        id="R2",
        description="Waste and fault detection",
        value=per_week,
        unit="false alerts per week",
        target=(
            "L1–L5 recommended in the first 3 working days of week 5 with estimates within "
            "±25%; E4 found within 30 minutes, E1 within one shift, E3 within 14 days; at most "
            "1 false alert per week in weeks 5–16"
        ),
        passed=passed,
        details=details,
    )


def early_warning(conn: Connection, plant: PlantConfig, scenario: Scenario) -> TargetResult:
    """R3: the E2 warning's lead over the unrepaired alarm, and healthy motors kept healthy."""
    e2 = next(event for event in scenario.events if event.code == "E2")
    # Without the repair the worn bearing reaches the alarm level on this day: the
    # counterfactual for E2, which the counterfactual database leaves out with every event.
    alarm_day = int(e2.params["alarm_day"])
    first_warning = conn.execute(
        select(func.min(motor_health.c.date)).where(
            motor_health.c.motor_id == e2.target, motor_health.c.state.in_(("warning", "alarm"))
        )
    ).scalar_one()
    if first_warning is None:
        raise RuntimeError(f"{e2.target} never warned")
    lead = alarm_day - _day_of(first_warning)
    faulty = {event.target for event in scenario.events if event.target}
    healthy_motors = [motor.id for motor in plant.motors if motor.id not in faulty]
    below_watch = conn.execute(
        select(func.count()).where(
            motor_health.c.motor_id.in_(healthy_motors),
            motor_health.c.date >= day_date(FIRST_IMPROVEMENT_DAY).isoformat(),
            motor_health.c.state.not_in(HEALTHY_STATES),
        )
    ).scalar_one()
    return TargetResult(
        id="R3",
        description="Early warning of motor faults",
        value=float(lead),
        unit="days of warning before the alarm",
        target="E2 warning at least 7 days before the unrepaired alarm; healthy motors never "
        "below Watch",
        passed=lead >= MIN_LEAD_DAYS and below_watch == 0,
        details={
            "first_warning_day": float(_day_of(first_warning)),
            "alarm_day": float(alarm_day),
            "healthy_motor_days_below_watch": float(below_watch),
        },
    )


def melting_plans(conn: Connection, plant: PlantConfig, tariff: TariffConfig) -> TargetResult:
    """R4: approved plans keep every hard limit in replay, keep furnace energy out of peak
    hours, and solve within 20 seconds."""
    days = _planned_days(conn)
    furnace_kwh = peak_kwh = 0.0
    day_shares = []
    for day in days:
        summary = period_summary(conn, plant, tariff, day_start_ts(day), day_start_ts(day + 1))
        kwh = (summary.sec_furnace or 0.0) * summary.liquid_t
        share = summary.peak_share or 0.0
        furnace_kwh += kwh
        peak_kwh += kwh * share
        day_shares.append(share)
    # Total over the planned days, as agreed for target R4; the worst day is reported too.
    peak_share = peak_kwh / furnace_kwh
    incomer = conn.execute(select(channel.c.id).where(channel.c.code == "INC")).scalar_one()
    max_demand = max(
        conn.execute(
            select(func.max(interval_15min.c.kw_avg)).where(
                interval_15min.c.channel_id == incomer,
                interval_15min.c.ts_start >= day_start_ts(day),
                interval_15min.c.ts_start < day_start_ts(day + 1),
            )
        ).scalar_one()
        for day in days
    )
    plans = conn.execute(
        select(
            schedule_plan.c.solver_status, schedule_plan.c.margins_json, schedule_plan.c.plan_json
        )
    ).all()
    smallest_margin = min(
        margin["smallest_margin"] for plan in plans for margin in json.loads(plan.margins_json)
    )
    solve_seconds = max(json.loads(plan.plan_json)["solve_seconds"] for plan in plans)
    feasible = all(plan.solver_status in ("optimal", "feasible") for plan in plans)
    passed = (
        feasible
        and smallest_margin >= 0
        and max_demand <= plant.demand_limit_kw
        and peak_share <= MAX_PEAK_SHARE
        and solve_seconds <= MAX_SOLVE_SECONDS
    )
    return TargetResult(
        id="R4",
        description="Melting plans",
        value=100 * peak_share,
        unit="% of furnace energy in peak hours",
        target="every plan keeps every hard limit in replay; furnace energy in peak hours at "
        "most 12% over the planned days; each plan solved within 20 seconds",
        passed=passed,
        details={
            "planned_days": float(len(days)),
            "plans_feasible": float(feasible),
            "smallest_plan_margin": smallest_margin,
            "max_demand_kw": max_demand,
            "demand_limit_kw": plant.demand_limit_kw,
            "max_day_peak_share_pct": 100 * max(day_shares),
            "days_above_12_pct": float(sum(1 for share in day_shares if share > MAX_PEAK_SHARE)),
            "max_solve_seconds": solve_seconds,
        },
    )


def verified_savings_accuracy(
    conn: Connection, cf_conn: Connection, plant: PlantConfig
) -> TargetResult:
    """R5: verified avoided energy on counted days against the counterfactual's."""
    counted = dict(
        conn.execute(
            select(mv_day.c.date, func.sum(mv_day.c.avoided_kwh))
            .where(mv_day.c.counted.is_(True))
            .group_by(mv_day.c.date)
        ).all()
    )
    story_kwh = _daily_kwh(conn, plant)
    cf_kwh = _daily_kwh(cf_conn, plant)
    verified = sum(counted.values())
    true_avoided = sum(cf_kwh[d] - story_kwh[d] for d in counted)
    error = verified / true_avoided - 1
    return TargetResult(
        id="R5",
        description="Accuracy of verified savings",
        value=100 * error,
        unit="% error",
        target="verified avoided energy on counted days in weeks 5–16 within ±5% of the "
        "counterfactual's",
        passed=abs(error) <= MAX_VERIFIED_ERROR,
        details={
            "counted_days": float(len(counted)),
            "verified_kwh": verified,
            "true_avoided_kwh": true_avoided,
        },
    )


def guardrail(conn: Connection) -> TargetResult:
    """R6: E5 drifts soon after rejects rise, its days are not counted, and Holds returns."""
    onset_ts = conn.execute(
        select(func.min(truth_label.c.start_ts)).where(truth_label.c.code == "E5")
    ).scalar_one()
    onset = day_index(onset_ts)
    states = {
        _day_of(d): state
        for d, state in conn.execute(select(guardrail_day.c.date, guardrail_day.c.state))
    }
    first_drift = min(d for d, state in states.items() if state == "drifts" and d >= onset)
    working_days = sum(1 for d in range(onset, first_drift + 1) if is_working_day(d))
    drifts_dates = [day_date(d).isoformat() for d, state in states.items() if state == "drifts"]
    counted_drifts = conn.execute(
        select(func.count(func.distinct(mv_day.c.date))).where(
            mv_day.c.date.in_(drifts_dates), mv_day.c.counted.is_(True)
        )
    ).scalar_one()
    revert_day = _in_effect_day(conn, "A11")
    holds_again = min(
        (d for d, state in states.items() if state == "holds" and d > revert_day), default=None
    )
    passed = (
        working_days <= MAX_WORKING_DAYS_TO_DRIFT
        and counted_drifts == 0
        and holds_again is not None
    )
    return TargetResult(
        id="R6",
        description="Guardrail",
        value=float(working_days),
        unit="working days from rejects rising to Drifts",
        target="E5 marked Drifts within 5 working days of rejects rising; no savings counted "
        "on Drifts days; Holds again after the revert",
        passed=passed,
        details={
            "rejects_rise_day": float(onset),
            "first_drifts_day": float(first_drift),
            "drifts_days_counted": float(counted_drifts),
            "revert_day": float(revert_day),
            "holds_again_day": float(holds_again or 0),
        },
    )


def headline(conn: Connection) -> TargetResult:
    """R7: plant SEC in weeks 13-16 against the adjusted baseline, with output and quality
    held."""
    first, last = (day_date(d).isoformat() for d in HEADLINE_DAYS)
    actual, baseline, verified_days = conn.execute(
        select(
            func.sum(mv_day.c.actual_kwh),
            func.sum(mv_day.c.adjusted_baseline_kwh),
            func.count(func.distinct(mv_day.c.date)),
        ).where(mv_day.c.date.between(first, last))
    ).one()
    # The same tonnes divide both, so the SEC reduction is the energy reduction.
    reduction = 1 - actual / baseline
    e5_dates = _event_dates(conn, "E5")
    planned, liquid, good, rejected = conn.execute(
        select(
            func.sum(shift_production.c.planned_t),
            func.sum(shift_production.c.liquid_t),
            func.sum(shift_production.c.good_castings_t),
            func.sum(shift_production.c.rejected_t),
        ).where(
            shift_production.c.date.between(first, last),
            shift_production.c.date.not_in(e5_dates),
        )
    ).one()
    output_ratio = liquid / planned
    reject_rate = rejected / (good + rejected)
    reference = learn_mv_references(conn).reject_rate_ref
    passed = (
        reduction >= MIN_SEC_REDUCTION
        and output_ratio >= MIN_OUTPUT_RATIO
        and abs(reject_rate - reference) <= MAX_REJECT_RISE
    )
    return TargetResult(
        id="R7",
        description="Headline result (calibration check)",
        value=100 * reduction,
        unit="% below the adjusted baseline",
        target="plant SEC in weeks 13–16 at least 10% below the adjusted baseline, output at "
        "least 98% of plan, rejection rate within 0.5 points of baseline outside E5",
        passed=passed,
        details={
            "verified_days": float(verified_days),
            "output_pct_of_plan": 100 * output_ratio,
            "reject_rate_pct": 100 * reject_rate,
            "baseline_reject_rate_pct": 100 * reference,
        },
    )


def _first_estimates(conn: Connection, start_ts: int, end_ts: int) -> dict[str, float]:
    """The estimated waste (kWh per working day) each chronic-loss rule's first recommendation
    carried when it was made in [start_ts, end_ts)."""
    rows = conn.execute(
        select(waste_event.c.rule_code, event_log.c.payload_json)
        .join(recommendation, recommendation.c.source_id == waste_event.c.id)
        .join(event_log, event_log.c.entity_id == recommendation.c.id)
        .where(
            recommendation.c.source_type == "waste_event",
            recommendation.c.created_ts >= start_ts,
            recommendation.c.created_ts < end_ts,
            # Chronic losses span the plant; a channel marks a one-off motor left running.
            waste_event.c.channel_id.is_(None) | (waste_event.c.rule_code != "W-IDLE"),
            event_log.c.entity_type == "recommendation",
            event_log.c.event_type == "created",
        )
        .order_by(recommendation.c.created_ts)
    ).all()
    estimates: dict[str, float] = {}
    for rule, payload_json in rows:
        estimates.setdefault(rule, float(json.loads(payload_json)["expected_kwh_per_day"]))
    return estimates


def _true_loss_per_working_day(conn: Connection, first_day: int, last_day: int) -> dict[str, float]:
    working = [d for d in range(first_day, last_day + 1) if is_working_day(d)]
    totals: dict[str, float] = {}
    for code, kwh in conn.execute(
        select(truth_label.c.code, func.sum(truth_label.c.true_kwh))
        .where(
            truth_label.c.kind == "loss",
            truth_label.c.start_ts.in_([day_start_ts(d) for d in working]),
        )
        .group_by(truth_label.c.code)
    ):
        totals[code] = kwh / len(working)
    return totals


def _detection_lag(conn: Connection, code: str, rules: tuple[str, ...]) -> int:
    """Seconds from the event's onset to the first matching event detected on its channel."""
    onset, end, channel_code = conn.execute(
        select(
            func.min(truth_label.c.start_ts),
            func.max(truth_label.c.end_ts),
            func.min(truth_label.c.channel_code),
        ).where(truth_label.c.code == code)
    ).one()
    detected = conn.execute(
        select(func.min(waste_event.c.detected_ts))
        .join(channel, channel.c.id == waste_event.c.channel_id)
        .where(
            channel.c.code == channel_code,
            waste_event.c.rule_code.in_(rules),
            waste_event.c.detected_ts >= onset,
            waste_event.c.start_ts < end,
        )
    ).scalar_one()
    if detected is None:
        raise RuntimeError(f"{code} was never detected")
    return int(detected - onset)


def _e3_lag(conn: Connection, plant: PlantConfig) -> int:
    """E3 (pump wear) counts as found by an unusual-load event or a repair recommendation."""
    onset = conn.execute(
        select(func.min(truth_label.c.start_ts)).where(truth_label.c.code == "E3")
    ).scalar_one()
    pump = next(motor.id for motor in plant.motors if motor.channel == "PUMP")
    repair = conn.execute(
        select(func.min(recommendation.c.created_ts)).where(
            recommendation.c.action_code == "A10",
            recommendation.c.target == pump,
            recommendation.c.created_ts >= onset,
        )
    ).scalar_one()
    try:
        anomaly = onset + _detection_lag(conn, "E3", ("ANOMALY",))
    except RuntimeError:
        anomaly = None
    found = [ts for ts in (repair, anomaly) if ts is not None]
    if not found:
        raise RuntimeError("E3 was never detected")
    return int(min(found) - onset)


def _false_alerts(conn: Connection, plant: PlantConfig) -> int:
    """Alerts in weeks 5-16 that report a problem the answer key does not have."""
    rows = conn.execute(
        select(alert.c.recommendation_id, alert.c.waste_event_id, alert.c.sent_ts).where(
            alert.c.type.in_(DETECTION_ALERTS),
            alert.c.sent_ts >= day_start_ts(FIRST_IMPROVEMENT_DAY),
            alert.c.sent_ts < day_start_ts(LAST_DAY + 1),
        )
    ).all()
    false = 0
    for rec_id, event_id, sent_ts in rows:
        rec = (
            None
            if rec_id is None
            else conn.execute(select(recommendation).where(recommendation.c.id == rec_id))
            .mappings()
            .one()
        )
        if rec is not None and rec["source_type"] == "waste_event":
            event_id = rec["source_id"]
        if event_id is not None:
            true = _event_is_true(conn, plant, int(event_id))
        elif rec is None or rec["source_type"] in ("scenario", "schedule_plan"):
            # The scripted proposal stands in for the supervisor's own idea: not a detection.
            continue
        elif rec["source_type"] == "health":
            motor_channel = next(m.channel for m in plant.motors if m.id == rec["target"])
            true = _fault_label(conn, motor_channel, rec["created_ts"] - 30 * DAY, sent_ts)
        else:
            true = _fault_label(conn, None, rec["created_ts"] - 7 * DAY, rec["created_ts"])
        false += not true
    return false


def _event_is_true(conn: Connection, plant: PlantConfig, event_id: int) -> bool:
    event = (
        conn.execute(
            select(waste_event, channel.c.code.label("channel_code"))
            .outerjoin(channel, channel.c.id == waste_event.c.channel_id)
            .where(waste_event.c.id == event_id)
        )
        .mappings()
        .one()
    )
    end = event["end_ts"] or event["detected_ts"]
    if event["rule_code"] == "W-KVA":
        return _block_passed_target(conn, plant, int(event["start_ts"]))
    # A chronic loss rule is checked against the loss it estimates; an alarm, an anomaly or a
    # power rule (W-PF, W-KVA) against the scripted faults on its channel.
    loss_rules = {rule for rules in LOSS_RULES.values() for rule in rules}
    chronic = event["rule_code"] in loss_rules and not (
        event["rule_code"] == "W-IDLE" and event["channel_code"] is not None
    )
    if chronic:
        loss = next(code for code, rules in LOSS_RULES.items() if event["rule_code"] in rules)
        return bool(
            conn.execute(
                select(func.count()).where(
                    truth_label.c.code == loss,
                    truth_label.c.true_kwh > 0,
                    truth_label.c.start_ts < end,
                    truth_label.c.end_ts > event["start_ts"],
                )
            ).scalar_one()
        )
    return _fault_label(conn, event["channel_code"], event["start_ts"], end)


def _block_passed_target(conn: Connection, plant: PlantConfig, block_start: int) -> bool:
    """Whether the incomer's 15-minute block really ended above the maximum demand target.

    The DISCOM bills the meter's own 15-minute reading, so the measured block, not the answer
    key, decides whether a demand warning was right.
    """
    row = conn.execute(
        select(interval_15min.c.kw_avg, interval_15min.c.kvar_avg)
        .join(channel, channel.c.id == interval_15min.c.channel_id)
        .where(channel.c.code == "INC", interval_15min.c.ts_start == block_start)
    ).first()
    if row is None or row.kvar_avg is None:
        return False
    return apparent_kva(row.kw_avg, row.kvar_avg) > plant.power.max_demand_target_kva


def _fault_label(conn: Connection, channel_code: str | None, start_ts: int, end_ts: int) -> bool:
    """Whether a scripted fault (E1-E6; X1 is a planned shift, not a fault) on the channel
    overlaps [start_ts, end_ts]."""
    same_channel = (
        truth_label.c.channel_code.is_(None)
        if channel_code is None
        else truth_label.c.channel_code == channel_code
    )
    return bool(
        conn.execute(
            select(func.count()).where(
                truth_label.c.kind == "event",
                truth_label.c.code.like("E%"),
                same_channel,
                truth_label.c.start_ts <= end_ts,
                truth_label.c.end_ts >= start_ts,
            )
        ).scalar_one()
    )


def _planned_days(conn: Connection) -> list[int]:
    """Story days that ran on an approved melting plan."""
    days = set()
    for (payload_json,) in conn.execute(
        select(event_log.c.payload_json)
        .join(recommendation, recommendation.c.id == event_log.c.entity_id)
        .where(
            event_log.c.entity_type == "recommendation",
            event_log.c.event_type == "status_changed",
            recommendation.c.source_type == "schedule_plan",
        )
    ):
        payload = json.loads(payload_json)
        if payload["status"] == "in_effect":
            days.add(int(payload["params"]["plan_day"]))
    return sorted(day for day in days if day <= LAST_DAY)


def _daily_kwh(conn: Connection, plant: PlantConfig) -> dict[str, float]:
    frame = shift_kpis(conn, plant, FIRST_IMPROVEMENT_DAY, LAST_DAY)
    daily = frame.groupby("date")["kwh_total"].sum()
    # The frame's dates are datetime.date values, whose str() is the ISO date mv_day uses.
    return {str(d): float(kwh) for d, kwh in daily.items()}


def _in_effect_day(conn: Connection, action_code: str) -> int:
    for payload_json, ts in conn.execute(
        select(event_log.c.payload_json, event_log.c.ts_sim)
        .join(recommendation, recommendation.c.id == event_log.c.entity_id)
        .where(
            event_log.c.entity_type == "recommendation",
            event_log.c.event_type == "status_changed",
            recommendation.c.action_code == action_code,
        )
        .order_by(event_log.c.ts_sim)
    ):
        if json.loads(payload_json)["status"] == "in_effect":
            return day_index(ts)
    raise RuntimeError(f"{action_code} never took effect")


def _event_dates(conn: Connection, code: str) -> list[str]:
    onset, end = conn.execute(
        select(func.min(truth_label.c.start_ts), func.max(truth_label.c.end_ts)).where(
            truth_label.c.code == code
        )
    ).one()
    return [day_date(d).isoformat() for d in range(day_index(onset), day_index(end - 1) + 1)]


def _day_of(iso_date: str) -> int:
    return (date.fromisoformat(iso_date) - SIM_DAY_1).days + 1
