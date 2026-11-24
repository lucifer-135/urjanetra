"""The recommender: turns findings into recommendations (ARCHITECTURE.md section 6.10).

It keeps at most one open recommendation per action, target and approval level, so repeated
detections update the evidence instead of creating duplicates. A finding about a problem that
has already been decided creates nothing new: the same waste event, a motor whose repair was
decided in the last 7 days, or an action and target rejected in the last 24 hours (the
supervisor has just said this is not waste).
"""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from sqlalchemy import Connection, insert, select, update

from urjanetra.analytics.health import MotorHealth
from urjanetra.analytics.rules import WasteEventDraft
from urjanetra.domain.config import PlantConfig
from urjanetra.domain.time import LEARNING_DAYS, day_index
from urjanetra.store.tables import recommendation
from urjanetra.workflow.catalogue import ActionSpec, ApprovalLevel
from urjanetra.workflow.constraints import ConstraintContext, ConstraintReport, check_action
from urjanetra.workflow.decisions import (
    OPEN_STATUSES,
    Actor,
    RecStatus,
    current_params,
    latest_status,
    record_status,
    status_as_of,
)
from urjanetra.workflow.events import append_event

ActionParams = dict[str, float]
SYSTEM = Actor(role="system", name="UrjaNetra")
HEALTH_COOLDOWN_SECONDS = 7 * 86_400
REJECTION_SILENCE_SECONDS = 86_400
# Smaller changes to an open recommendation's expected saving are not logged as new evidence.
EVIDENCE_CHANGE_SHARE = 0.02

# The action that fixes what each rule finds. Inform-level ones are notices, not decisions.
RULE_ACTIONS: dict[str, tuple[str, ApprovalLevel | None]] = {
    "W-AIR-BREAK": ("A2", None),
    "W-AIR-LEAK": ("A1", None),
    "W-HOLD": ("A3", None),
    "W-LID": ("A4", None),
    "W-PART": ("A5", None),
    # The melting planner proposes a plan for each day (A6); this says why it matters.
    "W-PEAK": ("A6", "inform"),
    "W-PUMP": ("A8", None),
    "W-LIGHT": ("A9", None),
    "W-PF": ("A12", None),
}
# An unusual load points to a repair or a switch-off, depending on the machine.
ANOMALY_ACTIONS = {"AIR": "A1", "SAND": "A7", "FETT": "A7", "PUMP": "A10"}


@dataclass(frozen=True)
class Finding:
    action_code: str
    target: str | None
    source_type: str
    source_id: int | None
    params: ActionParams
    expected_kwh_per_day: float
    expected_inr_per_day: float
    evidence: dict[str, float] = field(default_factory=dict)
    # Inform for learning-phase findings and operator alerts; otherwise the catalogue's level.
    approval_level: ApprovalLevel | None = None


def finding_from_event(event_id: int, draft: WasteEventDraft, plant: PlantConfig) -> Finding | None:
    """The recommendation a waste or anomaly event calls for, or None if no action fits."""
    level: ApprovalLevel | None = None
    target: str | None = None
    params: ActionParams = {}
    if draft.rule_code == "W-IDLE":
        action = "A7"
        if draft.channel is not None:
            # A motor running on a non-working day: an operator alert to switch it off now.
            target, level = draft.channel, "inform"
    elif draft.rule_code == "ANOMALY":
        anomaly_action = ANOMALY_ACTIONS.get(draft.channel or "")
        if anomaly_action is None:
            return None
        action = anomaly_action
        if action == "A10":
            target = next((m.id for m in plant.motors if m.channel == draft.channel), None)
            if target is None:
                return None
        elif action == "A7":
            target, level = draft.channel, "inform"
    elif draft.rule_code in RULE_ACTIONS:
        action, level = RULE_ACTIONS[draft.rule_code]
        if draft.rule_code == "W-HOLD":
            params = {"hold_target_min": draft.evidence["target_min"]}
        elif draft.rule_code == "W-PF":
            # The repair ends event E6 on the incomer (scenario key "A12:INC").
            target = draft.channel
    else:
        return None
    # During learning nobody changes the process, so every finding is for information.
    if day_index(draft.detected_ts) <= LEARNING_DAYS:
        level = "inform"
    return Finding(
        action_code=action,
        target=target,
        source_type="waste_event",
        source_id=event_id,
        params=params,
        expected_kwh_per_day=draft.kwh_per_day,
        expected_inr_per_day=draft.inr_per_day,
        evidence=dict(draft.evidence),
        approval_level=level,
    )


def finding_from_health(health: MotorHealth) -> Finding | None:
    """A repair in the next planned stop (A10) for a motor in Warning or Alarm."""
    if health.state not in ("warning", "alarm"):
        return None
    evidence = dict(health.evidence)
    if health.score is not None:
        evidence["health_score"] = health.score
    if health.days_to_alarm is not None:
        evidence["days_to_alarm"] = health.days_to_alarm
    return Finding(
        action_code="A10",
        target=health.motor_id,
        source_type="health",
        source_id=None,
        params={},
        expected_kwh_per_day=0.0,
        expected_inr_per_day=0.0,
        evidence=evidence,
    )


def recommend(
    conn: Connection,
    findings: Sequence[Finding],
    catalogue: Mapping[str, ActionSpec],
    ctx: ConstraintContext,
    ts: int,
) -> list[int]:
    """The recommendation that covers each finding: an open one updated, a decided one, or new."""
    ids = []
    for finding in findings:
        spec = catalogue[finding.action_code]
        level = finding.approval_level or spec.level
        open_id = _open_recommendation(conn, finding, level, ts)
        if open_id is not None:
            _update_evidence(conn, open_id, finding, spec, ctx, ts)
            ids.append(open_id)
            continue
        decided_id = _already_decided(conn, finding, ts)
        if decided_id is not None:
            ids.append(decided_id)
            continue
        ids.append(_create(conn, finding, spec, level, ctx, ts))
    return ids


def _matching(conn: Connection, finding: Finding, ts: int) -> list[dict[str, object]]:
    same_target = (
        recommendation.c.target.is_(None)
        if finding.target is None
        else recommendation.c.target == finding.target
    )
    rows = conn.execute(
        select(recommendation)
        .where(
            recommendation.c.action_code == finding.action_code,
            same_target,
            recommendation.c.created_ts <= ts,
        )
        .order_by(recommendation.c.id.desc())
    ).mappings()
    return [dict(row) for row in rows]


def _open_recommendation(
    conn: Connection, finding: Finding, level: ApprovalLevel, ts: int
) -> int | None:
    for row in _matching(conn, finding, ts):
        rec_id = int(str(row["id"]))
        if row["approval_level"] == level and status_as_of(conn, rec_id, ts) in OPEN_STATUSES:
            return rec_id
    return None


def _already_decided(conn: Connection, finding: Finding, ts: int) -> int | None:
    for row in _matching(conn, finding, ts):
        rec_id = int(str(row["id"]))
        status, changed_ts = latest_status(conn, rec_id, ts)
        if status in OPEN_STATUSES:
            continue
        same_event = (
            finding.source_id is not None
            and row["source_type"] == finding.source_type
            and row["source_id"] == finding.source_id
        )
        recent_health = (
            finding.source_type == "health"
            and row["source_type"] == "health"
            and changed_ts >= ts - HEALTH_COOLDOWN_SECONDS
        )
        recent_rejection = (
            status is RecStatus.REJECTED and changed_ts >= ts - REJECTION_SILENCE_SECONDS
        )
        if same_event or recent_health or recent_rejection:
            return rec_id
    return None


def _update_evidence(
    conn: Connection,
    rec_id: int,
    finding: Finding,
    spec: ActionSpec,
    ctx: ConstraintContext,
    ts: int,
) -> None:
    previous_kwh, previous_inr = conn.execute(
        select(recommendation.c.expected_kwh_per_day, recommendation.c.expected_inr_per_day).where(
            recommendation.c.id == rec_id
        )
    ).one()
    params = {**current_params(conn, rec_id), **finding.params}
    new_params = params != current_params(conn, rec_id)
    values: dict[str, object] = {
        "expected_kwh_per_day": finding.expected_kwh_per_day,
        "expected_inr_per_day": finding.expected_inr_per_day,
    }
    if new_params:
        # The finding brings new settings (a new melting plan, say), so they are checked again.
        values["constraint_report_json"] = _report_json(check_action(spec, params, ctx))
    conn.execute(update(recommendation).where(recommendation.c.id == rec_id).values(**values))
    changed = any(
        abs(new - old) > EVIDENCE_CHANGE_SHARE * max(abs(old), 1e-9)
        for new, old in (
            (finding.expected_kwh_per_day, previous_kwh),
            (finding.expected_inr_per_day, previous_inr),
        )
    )
    if not (changed or new_params):
        return
    append_event(
        conn,
        entity_type="recommendation",
        entity_id=rec_id,
        event_type="evidence_updated",
        ts_sim=ts,
        actor_role=SYSTEM.role,
        actor_name=SYSTEM.name,
        payload={
            "expected_kwh_per_day": finding.expected_kwh_per_day,
            "expected_inr_per_day": finding.expected_inr_per_day,
            "evidence": finding.evidence,
            "source_type": finding.source_type,
            "source_id": finding.source_id,
            **({"params": params} if new_params else {}),
        },
        ts_wall=ts,
    )


def _report_json(report: ConstraintReport) -> str:
    return json.dumps(
        {
            "passed": report.passed,
            "results": [
                {"name": r.name, "passed": r.passed, "message": r.message} for r in report.results
            ],
        }
    )


def _create(
    conn: Connection,
    finding: Finding,
    spec: ActionSpec,
    level: ApprovalLevel,
    ctx: ConstraintContext,
    ts: int,
) -> int:
    params = {**spec.default_params, **finding.params}
    report = check_action(spec, params, ctx)
    result = conn.execute(
        insert(recommendation).values(
            action_code=finding.action_code,
            target=finding.target,
            source_type=finding.source_type,
            source_id=finding.source_id,
            approval_level=level,
            expected_kwh_per_day=finding.expected_kwh_per_day,
            expected_inr_per_day=finding.expected_inr_per_day,
            constraint_report_json=_report_json(report),
            created_ts=ts,
        )
    )
    key = result.inserted_primary_key
    if key is None:
        raise RuntimeError("the database did not return the id of the new recommendation")
    rec_id = int(key[0])
    append_event(
        conn,
        entity_type="recommendation",
        entity_id=rec_id,
        event_type="created",
        ts_sim=ts,
        actor_role=SYSTEM.role,
        actor_name=SYSTEM.name,
        # The first estimate stays in the audit trail after later evidence updates the row.
        payload={
            "params": params,
            "evidence": finding.evidence,
            "expected_kwh_per_day": finding.expected_kwh_per_day,
            "expected_inr_per_day": finding.expected_inr_per_day,
        },
        ts_wall=ts,
    )
    if not report.passed:
        status = RecStatus.BLOCKED
    elif level == "inform":
        status = RecStatus.INFORMED
    else:
        status = RecStatus.PROPOSED
    record_status(conn, rec_id, status, SYSTEM, ts, ts_wall=ts)
    return rec_id
