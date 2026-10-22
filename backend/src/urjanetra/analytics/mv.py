"""Verification of savings (M&V) and guardrails (ARCHITECTURE.md section 6.12).

A day's avoided energy is the frozen baseline's adjusted expectation minus what the plant used.
Savings count only on days whose guardrails hold: output at least 98% of plan and rejects no
more than 1 percentage point above the learning phase. Right after a change the guardrails
say Checking, and those days are counted once the check that follows them holds.
"""

import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from sqlalchemy import Connection, func, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from urjanetra.analytics.baseline import GroupBaseline, predict
from urjanetra.analytics.kpis import LOAD_GROUPS, shift_kpis
from urjanetra.domain.config import PlantConfig
from urjanetra.domain.time import (
    LEARNING_DAYS,
    day_date,
    day_index,
    day_start_ts,
    is_working_day,
)
from urjanetra.store.tables import (
    event_log,
    guardrail_day,
    mv_day,
    recommendation,
    shift_energy,
    shift_production,
)
from urjanetra.workflow.catalogue import Touch, default_catalogue
from urjanetra.workflow.decisions import (
    IN_FORCE_STATUSES,
    STATUS_EVENT,
    Actor,
    RecStatus,
    record_status,
    status_as_of,
)
from urjanetra.workflow.recommend import Finding

GUARDRAIL_WORKING_DAYS = 5
CHECKING_WORKING_DAYS = 3
MIN_OUTPUT_RATIO = 0.98
REJECT_MARGIN = 0.01
REVERT_LOOKBACK_DAYS = 7
REVERTIBLE_TOUCHES = frozenset({Touch.FURNACE_PRACTICE, Touch.PROCESS_SETTINGS})
# Daily melting plans are routine, so a new plan is not a change the guardrails check.
ROUTINE_ACTIONS = frozenset({"A6"})
GUARDRAIL = Actor("system", "Guardrail check")
# A production date's night shift ends at 06:00 the next day, and the date is verified then.
VERIFY_HOUR = 6


class GuardrailState(StrEnum):
    CHECKING = "checking"
    HOLDS = "holds"
    DRIFTS = "drifts"
    NOT_APPLICABLE = "not_applicable"


@dataclass(frozen=True)
class MvReferences:
    baseline_price_inr_per_kwh: dict[str, float]
    reject_rate_ref: float


@dataclass(frozen=True)
class MvDayRow:
    date: date
    group: str
    adjusted_baseline_kwh: float
    actual_kwh: float
    avoided_kwh: float
    energy_saving_inr: float
    tod_saving_inr: float
    kg_co2_avoided: float
    counted: bool


@dataclass(frozen=True)
class GuardrailDay:
    date: date
    output_ratio: float
    reject_rate: float
    state: GuardrailState
    reasons: list[str]


@dataclass(frozen=True)
class Change:
    """A recommendation that took effect: a change the guardrails watch."""

    rec_id: int
    action_code: str
    effective_ts: int


def learn_mv_references(conn: Connection) -> MvReferences:
    """Each load group's average price over days 1-28, and their rejection rate."""
    dates = (day_date(1).isoformat(), day_date(LEARNING_DAYS).isoformat())
    prices = {
        group: cost / kwh
        for group, kwh, cost in conn.execute(
            select(
                shift_energy.c.group_code,
                func.sum(shift_energy.c.kwh),
                func.sum(shift_energy.c.cost_inr),
            )
            .where(shift_energy.c.date.between(*dates))
            .group_by(shift_energy.c.group_code)
        )
        if kwh
    }
    good, rejected = conn.execute(
        select(
            func.sum(shift_production.c.good_castings_t), func.sum(shift_production.c.rejected_t)
        ).where(shift_production.c.date.between(*dates))
    ).one()
    if not good:
        raise ValueError("there is no production in the learning phase to compare rejects with")
    return MvReferences(prices, rejected / (good + rejected))


def verify_day(
    conn: Connection,
    plant: PlantConfig,
    day: int,
    models: dict[str, GroupBaseline],
    refs: MvReferences,
) -> list[MvDayRow]:
    """Avoided energy, ₹ savings and CO₂ for each load group on production date `day`.

    Energy saving = avoided kWh × the group's baseline price; Time-of-Day saving = actual kWh ×
    baseline price − actual cost. Their sum is the adjusted baseline's cost minus actual cost.
    """
    shifts = shift_kpis(conn, plant, day, day)
    if len(shifts) < 3:
        raise ValueError(f"day {day} does not have all three shifts recorded yet")
    expected = predict(models, shifts)
    costs = dict(
        conn.execute(
            select(shift_energy.c.group_code, func.sum(shift_energy.c.cost_inr))
            .where(shift_energy.c.date == day_date(day).isoformat())
            .group_by(shift_energy.c.group_code)
        ).all()
    )
    rows = []
    for group in LOAD_GROUPS:
        baseline_kwh = float(expected[f"expected_{group}"].sum())
        actual_kwh = float(shifts[f"kwh_{group}"].sum())
        price = refs.baseline_price_inr_per_kwh[group]
        avoided = baseline_kwh - actual_kwh
        rows.append(
            MvDayRow(
                date=day_date(day),
                group=group,
                adjusted_baseline_kwh=baseline_kwh,
                actual_kwh=actual_kwh,
                avoided_kwh=avoided,
                energy_saving_inr=avoided * price,
                tod_saving_inr=actual_kwh * price - float(costs.get(group, 0.0)),
                kg_co2_avoided=avoided * plant.emission_kg_per_kwh,
                counted=False,
            )
        )
    return rows


def guardrail_for_day(conn: Connection, day: int, refs: MvReferences) -> GuardrailDay:
    """Checking within 3 working days of a change (counting its own day); otherwise Holds or
    Drifts on output and rejects over the last 5 working days after the latest change."""
    if not is_working_day(day):
        return GuardrailDay(
            day_date(day),
            1.0,
            0.0,
            GuardrailState.NOT_APPLICABLE,
            ["There is no production on the weekly off."],
        )
    window, last_change_day = _window(conn, day)
    # While checking, the window may still be empty, so the day itself is shown.
    output_ratio, reject_rate = _quality(conn, window or [day])
    since_change = (
        0
        if last_change_day is None
        else sum(1 for d in range(last_change_day, day + 1) if is_working_day(d))
    )
    if last_change_day is not None and since_change <= CHECKING_WORKING_DAYS:
        reason = (
            f"A change took effect on {day_date(last_change_day):%d %B}. It is checked for "
            f"{CHECKING_WORKING_DAYS} working days before its savings count."
        )
        return GuardrailDay(
            day_date(day), output_ratio, reject_rate, GuardrailState.CHECKING, [reason]
        )
    reasons = []
    if output_ratio < MIN_OUTPUT_RATIO:
        reasons.append(
            f"Output was {100 * output_ratio:.1f}% of plan; at least "
            f"{100 * MIN_OUTPUT_RATIO:.0f}% is needed."
        )
    limit = refs.reject_rate_ref + REJECT_MARGIN
    if reject_rate > limit:
        reasons.append(
            f"The rejection rate was {100 * reject_rate:.1f}% over the last {len(window)} "
            f"working days, above the limit of {100 * limit:.1f}% (usual level "
            f"{100 * refs.reject_rate_ref:.1f}%)."
        )
    state = GuardrailState.DRIFTS if reasons else GuardrailState.HOLDS
    return GuardrailDay(day_date(day), output_ratio, reject_rate, state, reasons)


def store_day(
    conn: Connection, rows: Sequence[MvDayRow], guardrail: GuardrailDay, refs: MvReferences
) -> None:
    """Save a day's verification and guardrail, replacing any earlier result for the day."""
    mv_insert = sqlite_insert(mv_day)
    conn.execute(
        mv_insert.on_conflict_do_update(
            index_elements=[mv_day.c.date, mv_day.c.group_code],
            set_={
                column: mv_insert.excluded[column]
                for column in (
                    "adjusted_baseline_kwh",
                    "actual_kwh",
                    "avoided_kwh",
                    "energy_saving_inr",
                    "tod_saving_inr",
                    "kg_co2_avoided",
                    "counted",
                )
            },
        ),
        [
            {
                "date": row.date.isoformat(),
                "group_code": row.group,
                "adjusted_baseline_kwh": row.adjusted_baseline_kwh,
                "actual_kwh": row.actual_kwh,
                "avoided_kwh": row.avoided_kwh,
                "energy_saving_inr": row.energy_saving_inr,
                "tod_saving_inr": row.tod_saving_inr,
                "kg_co2_avoided": row.kg_co2_avoided,
                "counted": row.counted,
            }
            for row in rows
        ],
    )
    guard_insert = sqlite_insert(guardrail_day).values(
        date=guardrail.date.isoformat(),
        output_ratio=guardrail.output_ratio,
        reject_rate=guardrail.reject_rate,
        reject_reference=refs.reject_rate_ref,
        state=guardrail.state.value,
        reasons_json=json.dumps(guardrail.reasons),
    )
    conn.execute(
        guard_insert.on_conflict_do_update(
            index_elements=[guardrail_day.c.date],
            set_={
                column: guard_insert.excluded[column]
                for column in (
                    "output_ratio",
                    "reject_rate",
                    "reject_reference",
                    "state",
                    "reasons_json",
                )
            },
        )
    )


def update_counted(conn: Connection, day: int) -> None:
    """Count the days that the guardrail states up to `day` allow (see `counted_flags`)."""
    states = sorted(
        (date.fromisoformat(d), GuardrailState(state))
        for d, state in conn.execute(
            select(guardrail_day.c.date, guardrail_day.c.state).where(
                guardrail_day.c.date <= day_date(day).isoformat()
            )
        )
    )
    counted_dates = [d.isoformat() for d, counted in counted_flags(states).items() if counted]
    conn.execute(mv_day.update().where(mv_day.c.date.in_(counted_dates)).values(counted=True))


def counted_flags(states: Sequence[tuple[date, GuardrailState]]) -> dict[date, bool]:
    """Whether each day counts, given the guardrail states known so far in date order.

    Holds days count. Checking days, and weekly offs, wait for the next Holds or Drifts: a
    Holds counts them too, a Drifts leaves them uncounted with itself.
    """
    counted = {}
    waiting: list[date] = []
    for day, state in states:
        if state in (GuardrailState.HOLDS, GuardrailState.DRIFTS):
            for earlier in [*waiting, day]:
                counted[earlier] = state is GuardrailState.HOLDS
            waiting = []
        else:
            waiting.append(day)
            counted[day] = False
    return counted


def changes_between(conn: Connection, start_ts: int, end_ts: int) -> list[Change]:
    """Changes that took effect in [start_ts, end_ts): approved or automatic actions, except
    the routine melting plans. Inform-level notices are not changes to the process."""
    rows = conn.execute(
        select(recommendation.c.id, recommendation.c.action_code, event_log.c.payload_json)
        .join(event_log, event_log.c.entity_id == recommendation.c.id)
        .where(
            event_log.c.entity_type == "recommendation",
            event_log.c.event_type == STATUS_EVENT,
            event_log.c.ts_sim >= start_ts,
            event_log.c.ts_sim < end_ts,
            recommendation.c.approval_level != "inform",
            recommendation.c.action_code.not_in(ROUTINE_ACTIONS),
        )
        .order_by(event_log.c.ts_sim, event_log.c.id)
    ).all()
    changes = []
    for rec_id, code, payload_json in rows:
        payload = json.loads(payload_json)
        if payload["status"] == RecStatus.IN_EFFECT.value:
            changes.append(Change(rec_id, code, int(payload["effective_ts"])))
    return changes


def drift_finding(conn: Connection, day: int) -> Finding | None:
    """On a Drifts day, propose reverting (A11) the most recent furnace practice or process
    change of the previous 7 days that is still in force."""
    row = (
        conn.execute(select(guardrail_day).where(guardrail_day.c.date == day_date(day).isoformat()))
        .mappings()
        .first()
    )
    if row is None or row["state"] != GuardrailState.DRIFTS.value:
        return None
    target = _revert_target(conn, day)
    if target is None:
        return None
    return Finding(
        action_code="A11",
        target=target.action_code,
        source_type="guardrail",
        source_id=None,
        params={"reverts_rec_id": float(target.rec_id)},
        expected_kwh_per_day=0.0,
        expected_inr_per_day=0.0,
        evidence={
            "reject_rate": row["reject_rate"],
            "reject_reference": row["reject_reference"],
            "output_ratio": row["output_ratio"],
            "changed_on_day": float(day_index(target.effective_ts)),
            "window_days": float(len(_window(conn, day)[0])),
        },
    )


def record_outcome(conn: Connection, day: int, ts: int) -> None:
    """Move changes along their lifecycle after day `day`'s guardrail: in effect to verified on
    Holds, and the change that a Drifts day blames to drifting."""
    state = conn.execute(
        select(guardrail_day.c.state).where(guardrail_day.c.date == day_date(day).isoformat())
    ).scalar_one_or_none()
    if state == GuardrailState.HOLDS.value:
        for change in changes_between(conn, day_start_ts(1), day_start_ts(day + 1)):
            if status_as_of(conn, change.rec_id, ts) is RecStatus.IN_EFFECT:
                record_status(conn, change.rec_id, RecStatus.VERIFIED, GUARDRAIL, ts)
    elif state == GuardrailState.DRIFTS.value:
        target = _revert_target(conn, day)
        if target is not None and status_as_of(conn, target.rec_id, ts) in (
            RecStatus.IN_EFFECT,
            RecStatus.VERIFIED,
        ):
            record_status(conn, target.rec_id, RecStatus.DRIFTING, GUARDRAIL, ts)


def _window(conn: Connection, day: int) -> tuple[list[int], int | None]:
    """The working days the guardrail judges on `day`, latest first, and the latest change's day.

    The window starts after the latest change, so earlier days do not dilute what it did. The
    change's own day is left out too: part of it ran before the change, and a furnace practice
    change only reaches the heats from the next day.
    """
    changes = changes_between(conn, day_start_ts(1), day_start_ts(day + 1))
    last_change_day = max((day_index(c.effective_ts) for c in changes), default=None)
    window = [
        d
        for d in range(day, 0, -1)
        if is_working_day(d) and (last_change_day is None or d > last_change_day)
    ][:GUARDRAIL_WORKING_DAYS]
    return window, last_change_day


def last_verified_day(ts: int) -> int:
    """The latest production date verified at or before `ts`."""
    return day_index(ts - VERIFY_HOUR * 3600) - 1


def _revert_target(conn: Connection, day: int) -> Change | None:
    catalogue = default_catalogue()
    end_ts = day_start_ts(day + 1)
    candidates = [
        change
        for change in changes_between(conn, day_start_ts(day + 1 - REVERT_LOOKBACK_DAYS), end_ts)
        if catalogue[change.action_code].touches & REVERTIBLE_TOUCHES
        and status_as_of(conn, change.rec_id, end_ts) in IN_FORCE_STATUSES
    ]
    return max(candidates, key=lambda change: change.effective_ts, default=None)


def _quality(conn: Connection, days: Sequence[int]) -> tuple[float, float]:
    """Output as a share of plan, and the rejection rate, over the given production dates."""
    planned, liquid, good, rejected = conn.execute(
        select(
            func.sum(shift_production.c.planned_t),
            func.sum(shift_production.c.liquid_t),
            func.sum(shift_production.c.good_castings_t),
            func.sum(shift_production.c.rejected_t),
        ).where(shift_production.c.date.in_([day_date(d).isoformat() for d in days]))
    ).one()
    output_ratio = liquid / planned if planned else 1.0
    reject_rate = rejected / (good + rejected) if good or rejected else 0.0
    return float(output_ratio), float(reject_rate)
