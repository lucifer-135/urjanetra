import json
from datetime import date, timedelta
from pathlib import Path

import pytest
from sqlalchemy import Connection, func, insert, select

from urjanetra.analytics.kpis import shift_kpis
from urjanetra.analytics.mv import (
    GuardrailState,
    MvReferences,
    guardrail_for_day,
    learn_mv_references,
    update_counted,
)
from urjanetra.domain.config import load_plant_config
from urjanetra.domain.time import SIM_DAY_1, day_index, day_start_ts, is_working_day
from urjanetra.runtime.story import SeedReport
from urjanetra.store.db import make_engine
from urjanetra.store.tables import (
    alert,
    event_log,
    guardrail_day,
    mv_day,
    recommendation,
    shift_energy,
    shift_production,
)
from urjanetra.workflow.catalogue import load_catalogue
from urjanetra.workflow.constraints import ConstraintContext
from urjanetra.workflow.decisions import Actor, decide, mark_done
from urjanetra.workflow.recommend import Finding, recommend

HOUR = 3600
REFS = MvReferences(baseline_price_inr_per_kwh={}, reject_rate_ref=0.04)


def date_of(day: int) -> str:
    return (SIM_DAY_1 + timedelta(days=day - 1)).isoformat()


def add_production(conn: Connection, first_day: int, last_day: int, reject_rate: float) -> None:
    rows = []
    for day in range(first_day, last_day + 1):
        tonnes = 3.4 if is_working_day(day) else 0.0
        for shift in "ABC":
            castings = tonnes * 0.65
            rows.append(
                {
                    "date": date_of(day),
                    "shift": shift,
                    "planned_t": tonnes,
                    "liquid_t": tonnes,
                    "good_castings_t": castings * (1 - reject_rate),
                    "rejected_t": castings * reject_rate,
                    "sg_share": 0.4,
                    "ambient_c": 25.0,
                }
            )
    conn.execute(insert(shift_production), rows)


def put_in_effect(conn: Connection, action: str, ts: int) -> int:
    context = ConstraintContext(load_plant_config(), ts, {}, None)
    finding = Finding(action, None, "waste_event", 1, {}, 100.0, 750.0, {})
    [rec_id] = recommend(conn, [finding], load_catalogue(), context, ts - HOUR)
    decide(conn, rec_id, "approve", Actor("supervisor", "Supervisor"), ts - HOUR // 2)
    mark_done(conn, rec_id, Actor("operator", "Operator"), ts)
    return rec_id


def test_checking_window(conn: Connection) -> None:
    add_production(conn, 20, 40, reject_rate=0.04)
    put_in_effect(conn, "A4", day_start_ts(30) + 14 * HOUR)

    states = [guardrail_for_day(conn, day, REFS).state for day in range(30, 34)]

    assert states == [
        GuardrailState.CHECKING,
        GuardrailState.CHECKING,
        GuardrailState.CHECKING,
        GuardrailState.HOLDS,
    ]


def test_drifts_on_rejects(conn: Connection) -> None:
    add_production(conn, 20, 40, reject_rate=0.06)

    guardrail = guardrail_for_day(conn, 40, REFS)

    assert guardrail.state is GuardrailState.DRIFTS
    assert any("rejection rate" in reason for reason in guardrail.reasons)


def store_day(conn: Connection, day: int, state: GuardrailState) -> None:
    conn.execute(
        insert(mv_day).values(
            date=date_of(day),
            group_code="furnace",
            adjusted_baseline_kwh=6000.0,
            actual_kwh=5500.0,
            avoided_kwh=500.0,
            energy_saving_inr=3750.0,
            tod_saving_inr=0.0,
            kg_co2_avoided=363.5,
            counted=False,
        )
    )
    conn.execute(
        insert(guardrail_day).values(
            date=date_of(day),
            output_ratio=1.0,
            reject_rate=0.04,
            reject_reference=0.04,
            state=state.value,
            reasons_json="[]",
        )
    )
    update_counted(conn, day)


def counted(conn: Connection) -> dict[int, bool]:
    rows = conn.execute(select(mv_day.c.date, mv_day.c.counted)).all()
    return {(date.fromisoformat(d) - SIM_DAY_1).days + 1: bool(c) for d, c in rows}


def test_retroactive_counting(conn: Connection) -> None:
    for day in (30, 31, 32):
        store_day(conn, day, GuardrailState.CHECKING)
    before = counted(conn)

    store_day(conn, 33, GuardrailState.HOLDS)

    assert before == {30: False, 31: False, 32: False}
    assert counted(conn) == {30: True, 31: True, 32: True, 33: True}


def test_checking_then_drifts_stays_uncounted(conn: Connection) -> None:
    for day in (30, 31, 32):
        store_day(conn, day, GuardrailState.CHECKING)

    store_day(conn, 33, GuardrailState.DRIFTS)

    assert counted(conn) == {30: False, 31: False, 32: False, 33: False}


def story_days(story: Path) -> tuple[dict[int, str], dict[int, bool]]:
    engine = make_engine(story)
    with engine.connect() as connection:
        states = {
            (SIM_DAY_1.fromisoformat(d) - SIM_DAY_1).days + 1: s
            for d, s in connection.execute(select(guardrail_day.c.date, guardrail_day.c.state))
        }
        counted_days = {
            (SIM_DAY_1.fromisoformat(d) - SIM_DAY_1).days + 1: bool(c)
            for d, c in connection.execute(
                select(mv_day.c.date, mv_day.c.counted).where(mv_day.c.group_code == "furnace")
            )
        }
    engine.dispose()
    return states, counted_days


def effective_day(story: Path, action: str, target: str | None, hold_target: float | None) -> int:
    engine = make_engine(story)
    with engine.connect() as connection:
        rows = connection.execute(
            select(event_log.c.ts_sim, event_log.c.payload_json)
            .join(recommendation, recommendation.c.id == event_log.c.entity_id)
            .where(
                event_log.c.entity_type == "recommendation",
                event_log.c.event_type == "status_changed",
                recommendation.c.action_code == action,
            )
            .order_by(event_log.c.ts_sim)
        ).all()
    engine.dispose()
    for ts, payload_json in rows:
        payload = json.loads(payload_json)
        params = payload.get("params", {})
        if payload["status"] == "in_effect" and (
            hold_target is None or params.get("hold_target_min") == hold_target
        ):
            return day_index(ts)
    raise AssertionError(f"{action} never took effect")


@pytest.mark.slow
def test_money_identity(full_seed: SeedReport) -> None:
    engine = make_engine(full_seed.story_path)
    with engine.connect() as connection:
        refs = learn_mv_references(connection)
        rows = connection.execute(select(mv_day)).mappings().all()
        costs = {
            (d, group): cost
            for d, group, cost in connection.execute(
                select(
                    shift_energy.c.date,
                    shift_energy.c.group_code,
                    func.sum(shift_energy.c.cost_inr),
                ).group_by(shift_energy.c.date, shift_energy.c.group_code)
            )
        }
    engine.dispose()

    assert len(rows) >= 5 * 80
    for row in rows:
        price = refs.baseline_price_inr_per_kwh[row["group_code"]]
        baseline_cost = row["adjusted_baseline_kwh"] * price
        actual_cost = costs[row["date"], row["group_code"]]
        saving = row["energy_saving_inr"] + row["tod_saving_inr"]
        assert saving == pytest.approx(baseline_cost - actual_cost, abs=0.01)


@pytest.mark.slow
def test_e5_drifts(full_seed: SeedReport) -> None:
    states, counted_days = story_days(full_seed.story_path)
    stricter = effective_day(full_seed.story_path, "A3", None, 12.0)
    revert = effective_day(full_seed.story_path, "A11", "A3", None)

    working_after = [d for d in range(stricter + 1, 113) if is_working_day(d)]
    first_drift = min(d for d, s in states.items() if s == "drifts" and d >= stricter)
    assert first_drift <= working_after[4]
    assert all(not counted_days[d] for d in range(stricter, revert) if d in counted_days)
    working_after_revert = [d for d in range(revert + 1, 113) if is_working_day(d)]
    holds_again = min(d for d, s in states.items() if s == "holds" and d > revert)
    assert holds_again <= working_after_revert[3]


@pytest.mark.slow
def test_revert_target(full_seed: SeedReport) -> None:
    engine = make_engine(full_seed.story_path)
    with engine.connect() as connection:
        reverts = connection.execute(
            select(recommendation.c.target, recommendation.c.source_type).where(
                recommendation.c.action_code == "A11"
            )
        ).all()
    engine.dispose()

    assert reverts == [("A3", "guardrail")]
    assert full_seed.skipped_decisions == []


@pytest.mark.slow
def test_r5_accuracy(full_seed: SeedReport) -> None:
    plant = load_plant_config()
    story, counterfactual = (
        make_engine(full_seed.story_path),
        make_engine(full_seed.counterfactual_path),
    )
    with story.connect() as connection:
        rows = connection.execute(
            select(mv_day.c.date, mv_day.c.avoided_kwh).where(mv_day.c.counted.is_(True))
        ).all()
        story_kwh = shift_kpis(connection, plant, 29, 112).groupby("date")["kwh_total"].sum()
    with counterfactual.connect() as connection:
        cf_kwh = shift_kpis(connection, plant, 29, 112).groupby("date")["kwh_total"].sum()
    story.dispose()
    counterfactual.dispose()

    counted_dates = {d for d, _ in rows}
    verified = sum(kwh for _, kwh in rows)
    true_avoided = sum(
        cf_kwh[day] - story_kwh[day] for day in story_kwh.index if day.isoformat() in counted_dates
    )
    assert len(counted_dates) >= 40
    assert verified == pytest.approx(true_avoided, rel=0.05)


@pytest.mark.slow
def test_drift_alert(full_seed: SeedReport) -> None:
    engine = make_engine(full_seed.story_path)
    with engine.connect() as connection:
        bodies = connection.execute(
            select(alert.c.recipient_role, alert.c.body).where(alert.c.type == "guardrail_drift")
        ).all()
    engine.dispose()

    assert [role for role, _ in bodies] == ["supervisor", "owner"]
    assert "rejection rate" in bodies[0][1]
