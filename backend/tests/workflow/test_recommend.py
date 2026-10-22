import json
from collections.abc import Callable

from sqlalchemy import Connection, select

from urjanetra.domain.time import day_start_ts
from urjanetra.runtime.pipeline import behaviour_at, make_context
from urjanetra.store.tables import event_log, recommendation
from urjanetra.workflow.decisions import Actor, active_actions, decide, mark_done
from urjanetra.workflow.recommend import Finding

DAY = 86_400
HOUR = 3600

DAY_40 = day_start_ts(40)
ProposeFn = Callable[..., int]


def test_dedupe(conn: Connection, propose: ProposeFn, hold_finding: Callable[..., Finding]) -> None:
    first = propose(hold_finding(kwh_per_day=400.0), ts=DAY_40)
    second = propose(hold_finding(kwh_per_day=380.0), ts=DAY_40 + DAY)

    assert second == first
    rows = conn.execute(select(recommendation)).mappings().all()
    assert len(rows) == 1
    assert rows[0]["expected_kwh_per_day"] == 380.0
    updates = conn.execute(
        select(event_log.c.payload_json).where(event_log.c.event_type == "evidence_updated")
    ).scalars()
    assert [json.loads(payload)["expected_kwh_per_day"] for payload in updates] == [380.0]


def test_decided_problem_is_not_proposed_again(
    conn: Connection, propose: ProposeFn, hold_finding: Callable[..., Finding]
) -> None:
    rec_id = propose()
    decide(conn, rec_id, "approve", Actor("supervisor", "Supervisor"), DAY_40 + HOUR)
    mark_done(conn, rec_id, Actor("operator", "Operator"), DAY_40 + 2 * HOUR)

    # The same waste event is still open while its 7-day window holds the old practice.
    again = propose(hold_finding(source_id=1), ts=DAY_40 + DAY)
    other_event = propose(hold_finding(source_id=2), ts=DAY_40 + DAY)

    assert again == rec_id
    assert other_event != rec_id


def test_actions_change_behaviour(conn: Connection, propose: ProposeFn) -> None:
    ctx = make_context(conn, 42, "demo")
    leak = Finding(
        action_code="A1",
        target=None,
        source_type="waste_event",
        source_id=7,
        params={},
        expected_kwh_per_day=80.0,
        expected_inr_per_day=600.0,
        evidence={"leak_share": 0.3},
    )
    rec_id = propose(leak)
    decide(conn, rec_id, "approve", Actor("supervisor", "Supervisor"), DAY_40 + HOUR)
    done_at = DAY_40 + 2 * HOUR

    mark_done(conn, rec_id, Actor("operator", "Operator"), done_at)

    assert active_actions(conn, done_at)["A1"]["effective_ts"] == done_at
    assert behaviour_at(ctx, done_at + 60).aux.leak_fraction == 0.10
    assert behaviour_at(ctx, done_at - 60).aux.leak_fraction == 0.30


def test_created_event_keeps_first_estimate(
    conn: Connection, propose: ProposeFn, hold_finding: Callable[..., Finding]
) -> None:
    rec_id = propose(hold_finding(kwh_per_day=400.0), ts=DAY_40)
    propose(hold_finding(kwh_per_day=380.0), ts=DAY_40 + DAY)

    created = conn.execute(
        select(event_log.c.payload_json).where(
            event_log.c.entity_id == rec_id, event_log.c.event_type == "created"
        )
    ).scalar_one()

    assert json.loads(created)["expected_kwh_per_day"] == 400.0
