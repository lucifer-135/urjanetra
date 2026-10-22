from collections.abc import Callable

import pytest
from sqlalchemy import Connection, func, select

from urjanetra.domain.time import day_start_ts
from urjanetra.store.tables import event_log
from urjanetra.workflow.decisions import (
    Actor,
    InvalidTransition,
    ReasonRequired,
    RecStatus,
    active_actions,
    decide,
    mark_done,
    status_as_of,
)
from urjanetra.workflow.recommend import Finding

SUPERVISOR = Actor(role="supervisor", name="Supervisor")
OPERATOR = Actor(role="operator", name="Operator")
HOUR = 3600

DAY_40 = day_start_ts(40)
ProposeFn = Callable[..., int]


def test_decide_flow(conn: Connection, propose: ProposeFn) -> None:
    rec_id = propose()

    assert status_as_of(conn, rec_id, DAY_40) is RecStatus.PROPOSED
    assert decide(conn, rec_id, "approve", SUPERVISOR, DAY_40 + HOUR) is RecStatus.APPROVED
    assert mark_done(conn, rec_id, OPERATOR, DAY_40 + 2 * HOUR) is RecStatus.IN_EFFECT
    assert status_as_of(conn, rec_id, DAY_40 + 2 * HOUR) is RecStatus.IN_EFFECT


def test_reject_requires_reason(conn: Connection, propose: ProposeFn) -> None:
    rec_id = propose()

    with pytest.raises(ReasonRequired):
        decide(conn, rec_id, "reject", SUPERVISOR, DAY_40 + HOUR)
    assert status_as_of(conn, rec_id, DAY_40 + HOUR) is RecStatus.PROPOSED
    assert (
        decide(conn, rec_id, "reject", SUPERVISOR, DAY_40 + HOUR, reason="Not this week.")
        is RecStatus.REJECTED
    )


def test_double_approve(conn: Connection, propose: ProposeFn) -> None:
    rec_id = propose()
    decide(conn, rec_id, "approve", SUPERVISOR, DAY_40 + HOUR)

    with pytest.raises(InvalidTransition, match="already approved by the Supervisor"):
        decide(conn, rec_id, "approve", SUPERVISOR, DAY_40 + 2 * HOUR)

    approvals = conn.execute(
        select(func.count())
        .select_from(event_log)
        .where(
            event_log.c.entity_id == rec_id,
            event_log.c.payload_json.like('%"status": "approved"%'),
        )
    ).scalar_one()
    assert approvals == 1


def test_later_resurfaces(conn: Connection, propose: ProposeFn) -> None:
    rec_id = propose()
    ten = day_start_ts(40) + 10 * HOUR

    decide(conn, rec_id, "later", SUPERVISOR, ten)

    assert status_as_of(conn, rec_id, ten + 3 * HOUR + 59 * 60) is RecStatus.DEFERRED
    # Shift B starts at 14:00, and the recommendation is back for a decision.
    assert status_as_of(conn, rec_id, ten + 4 * HOUR) is RecStatus.PROPOSED


def test_status_as_of(conn: Connection, propose: ProposeFn) -> None:
    rec_id = propose(ts=0)

    decide(conn, rec_id, "approve", SUPERVISOR, 100)

    assert status_as_of(conn, rec_id, 99) is RecStatus.PROPOSED
    assert status_as_of(conn, rec_id, 100) is RecStatus.APPROVED


def test_revert_ends_the_change(conn: Connection, propose: ProposeFn) -> None:
    stricter = propose()
    decide(conn, stricter, "approve", SUPERVISOR, DAY_40 + HOUR)
    mark_done(conn, stricter, OPERATOR, DAY_40 + 2 * HOUR)
    revert_finding = Finding(
        "A11", "A3", "guardrail", None, {"reverts_rec_id": float(stricter)}, 0.0, 0.0, {}
    )
    revert = propose(revert_finding, ts=DAY_40 + 24 * HOUR)
    decide(conn, revert, "approve", SUPERVISOR, DAY_40 + 25 * HOUR)

    mark_done(conn, revert, OPERATOR, DAY_40 + 26 * HOUR)

    assert status_as_of(conn, stricter, DAY_40 + 26 * HOUR) is RecStatus.REVERTED
    assert "A3" in active_actions(conn, DAY_40 + 25 * HOUR)
    assert "A3" not in active_actions(conn, DAY_40 + 26 * HOUR)
