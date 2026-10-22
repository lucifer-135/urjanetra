"""Recommendation statuses, decisions and the actions in effect (ARCHITECTURE.md section 6.10).

A status is never stored on the recommendation. It is the latest status change in the event log
at or before a time, so Story mode can show any moment of the story as it was.
"""

import json
from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

from sqlalchemy import Connection, select

from urjanetra.domain.time import shift_bounds, shift_of, to_plant_time
from urjanetra.store.tables import event_log, recommendation
from urjanetra.workflow.catalogue import default_catalogue
from urjanetra.workflow.events import append_event

ActionParams = dict[str, float]
Decision = Literal["approve", "reject", "later"]
STATUS_EVENT = "status_changed"


class RecStatus(StrEnum):
    NEW = "new"
    PROPOSED = "proposed"
    INFORMED = "informed"
    BLOCKED = "blocked"
    APPROVED = "approved"
    REJECTED = "rejected"
    DEFERRED = "deferred"
    IN_EFFECT = "in_effect"
    VERIFIED = "verified"
    DRIFTING = "drifting"
    REVERTED = "reverted"


# Still waiting for a decision or for the work to be done.
OPEN_STATUSES = frozenset(
    {RecStatus.PROPOSED, RecStatus.DEFERRED, RecStatus.APPROVED, RecStatus.INFORMED}
)
# The change is part of how the plant runs now.
IN_FORCE_STATUSES = frozenset({RecStatus.IN_EFFECT, RecStatus.VERIFIED, RecStatus.DRIFTING})


@dataclass(frozen=True)
class Actor:
    role: Literal["owner", "supervisor", "operator", "system"]
    name: str


class InvalidTransition(Exception):
    """The decision does not fit the recommendation's status; the message says why."""


class ReasonRequired(ValueError):
    """A rejection needs a reason."""


def status_as_of(conn: Connection, rec_id: int, ts: int) -> RecStatus:
    """The recommendation's status at `ts`. A postponed one returns at the next shift start."""
    return latest_status(conn, rec_id, ts)[0]


def latest_status(conn: Connection, rec_id: int, ts: int) -> tuple[RecStatus, int]:
    """The status at `ts` and when the latest status change was recorded."""
    row = conn.execute(
        select(event_log.c.ts_sim, event_log.c.payload_json)
        .where(
            event_log.c.entity_type == "recommendation",
            event_log.c.entity_id == rec_id,
            event_log.c.event_type == STATUS_EVENT,
            event_log.c.ts_sim <= ts,
        )
        .order_by(event_log.c.ts_sim.desc(), event_log.c.id.desc())
        .limit(1)
    ).first()
    if row is None:
        raise LookupError(f"recommendation {rec_id} did not exist at {ts}")
    status = RecStatus(json.loads(row.payload_json)["status"])
    resurfaces_ts = shift_bounds(shift_of(row.ts_sim))[1]
    if status is RecStatus.DEFERRED and ts >= resurfaces_ts:
        return RecStatus.PROPOSED, resurfaces_ts
    return status, int(row.ts_sim)


def record_status(
    conn: Connection,
    rec_id: int,
    status: RecStatus,
    actor: Actor,
    ts: int,
    details: dict[str, object] | None = None,
    ts_wall: int | None = None,
) -> RecStatus:
    append_event(
        conn,
        entity_type="recommendation",
        entity_id=rec_id,
        event_type=STATUS_EVENT,
        ts_sim=ts,
        actor_role=actor.role,
        actor_name=actor.name,
        payload={"status": status.value, **(details or {})},
        ts_wall=ts_wall,
    )
    return status


def decide(
    conn: Connection,
    rec_id: int,
    decision: Decision,
    actor: Actor,
    ts: int,
    reason: str | None = None,
    *,
    params: ActionParams | None = None,
    ts_wall: int | None = None,
) -> RecStatus:
    """Approve, reject (with a reason) or postpone a proposed recommendation at `ts`.

    Approving an automatic action puts it in effect at once (it was approved for every future
    trigger), and so does approving an action that takes effect on approval, such as a melting
    plan. `params` lets the approver change the action's settings.
    """
    current = status_as_of(conn, rec_id, ts)
    allowed = (
        {RecStatus.PROPOSED, RecStatus.INFORMED} if decision == "reject" else {RecStatus.PROPOSED}
    )
    if current not in allowed:
        raise InvalidTransition(_not_allowed(conn, rec_id, ts, current, decision))
    if decision == "reject" and not (reason and reason.strip()):
        raise ReasonRequired("A reason is needed to reject a recommendation.")

    details: dict[str, object] = {}
    if decision == "approve":
        level, code = conn.execute(
            select(recommendation.c.approval_level, recommendation.c.action_code).where(
                recommendation.c.id == rec_id
            )
        ).one()
        at_once = level == "auto" or default_catalogue()[code].effective_on_approval
        new = RecStatus.IN_EFFECT if at_once else RecStatus.APPROVED
        details["params"] = {**current_params(conn, rec_id), **(params or {})}
        if new is RecStatus.IN_EFFECT:
            details["effective_ts"] = ts
    elif decision == "reject":
        new = RecStatus.REJECTED
        details["reason"] = reason
    else:
        new = RecStatus.DEFERRED
    return record_status(conn, rec_id, new, actor, ts, details, ts_wall)


def mark_done(
    conn: Connection, rec_id: int, actor: Actor, ts: int, *, ts_wall: int | None = None
) -> RecStatus:
    """The operator has done the approved work (or acted on an alert): it is in effect now."""
    current = status_as_of(conn, rec_id, ts)
    if current not in {RecStatus.APPROVED, RecStatus.INFORMED}:
        raise InvalidTransition(_not_allowed(conn, rec_id, ts, current, "done"))
    details: dict[str, object] = {"effective_ts": ts, "params": current_params(conn, rec_id)}
    return record_status(conn, rec_id, RecStatus.IN_EFFECT, actor, ts, details, ts_wall)


def current_params(conn: Connection, rec_id: int) -> ActionParams:
    """The action settings of the latest event that set them (creation or approval)."""
    for (payload_json,) in conn.execute(
        select(event_log.c.payload_json)
        .where(event_log.c.entity_type == "recommendation", event_log.c.entity_id == rec_id)
        .order_by(event_log.c.ts_sim.desc(), event_log.c.id.desc())
    ):
        payload = json.loads(payload_json)
        if "params" in payload:
            return {name: float(value) for name, value in payload["params"].items()}
    return {}


def active_actions(conn: Connection, ts: int) -> dict[str, ActionParams]:
    """Actions in force at `ts`, keyed by code or "code:target", with their `effective_ts`.

    When the same action is in force more than once, the latest change wins. An A11 revert in
    force removes the latest change of the action it reverts.
    """
    rows = conn.execute(
        select(
            recommendation.c.id,
            recommendation.c.action_code,
            recommendation.c.target,
            event_log.c.payload_json,
        )
        .join(event_log, event_log.c.entity_id == recommendation.c.id)
        .where(
            event_log.c.entity_type == "recommendation",
            event_log.c.event_type == STATUS_EVENT,
            event_log.c.ts_sim <= ts,
        )
        .order_by(event_log.c.ts_sim, event_log.c.id)
    ).all()
    latest: dict[int, tuple[str, str | None, RecStatus]] = {}
    effective: dict[int, tuple[float, ActionParams]] = {}
    for rec_id, code, target, payload_json in rows:
        payload = json.loads(payload_json)
        status = RecStatus(payload["status"])
        latest[rec_id] = (code, target, status)
        if status is RecStatus.IN_EFFECT:
            params = {name: float(value) for name, value in payload.get("params", {}).items()}
            effective[rec_id] = (float(payload["effective_ts"]), params)

    in_force = [
        (effective[rec_id][0], rec_id, code, target)
        for rec_id, (code, target, status) in latest.items()
        if status in IN_FORCE_STATUSES and rec_id in effective
    ]
    reverted = set()
    for revert_ts, _, code, target in sorted(in_force):
        if code != "A11" or target is None:
            continue
        earlier = [
            (when, rec_id)
            for when, rec_id, other, _ in in_force
            if other == target and when <= revert_ts and rec_id not in reverted
        ]
        if earlier:
            reverted.add(max(earlier)[1])

    actions: dict[str, ActionParams] = {}
    for when, rec_id, code, target in sorted(in_force):
        if code == "A11" or rec_id in reverted:
            continue
        key = code if target is None else f"{code}:{target}"
        actions[key] = {**effective[rec_id][1], "effective_ts": when}
    return actions


_STATUS_WORDS = {
    RecStatus.APPROVED: "approved",
    RecStatus.REJECTED: "rejected",
    RecStatus.DEFERRED: "postponed",
    RecStatus.IN_EFFECT: "put in effect",
    RecStatus.VERIFIED: "verified",
    RecStatus.DRIFTING: "put in effect",
    RecStatus.REVERTED: "reverted",
}


def _not_allowed(conn: Connection, rec_id: int, ts: int, current: RecStatus, attempted: str) -> str:
    """A plain sentence for a decision that does not fit the current status."""
    if current is RecStatus.BLOCKED:
        return "This recommendation is blocked by a limit, so it cannot be approved."
    if current is RecStatus.INFORMED:
        return "This message was sent for information, so there is nothing to approve."
    if current is RecStatus.PROPOSED and attempted == "done":
        return "The work can only be marked done after the change is approved."
    row = conn.execute(
        select(event_log.c.ts_sim, event_log.c.actor_role)
        .where(
            event_log.c.entity_type == "recommendation",
            event_log.c.entity_id == rec_id,
            event_log.c.event_type == STATUS_EVENT,
            event_log.c.ts_sim <= ts,
        )
        .order_by(event_log.c.ts_sim.desc(), event_log.c.id.desc())
        .limit(1)
    ).one()
    word = _STATUS_WORDS.get(current, current.value.replace("_", " "))
    when = to_plant_time(row.ts_sim).strftime("%H:%M")
    return (
        f"This recommendation was already {word} by the {row.actor_role.capitalize()} "
        f"at {when}. No change was made."
    )
