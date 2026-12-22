"""Alerts in English and Hindi, and replies to them (ARCHITECTURE.md section 6.11).

Hindi is used only in alert message bodies. Each alert stores its values, so the in-app preview
can render it in either language. Replies go through the same decide and mark_done calls as the
dashboard, so a decision made in one place is seen in the other.
"""

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import cache
from importlib import resources
from typing import Literal, Protocol

import yaml
from sqlalchemy import Connection, and_, insert, select, update

from urjanetra.domain.format import format_inr, format_number_in
from urjanetra.domain.time import (
    LEARNING_DAYS,
    day_date,
    day_index,
    day_start_ts,
    is_working_day,
    to_plant_time,
)
from urjanetra.store.tables import (
    alert,
    channel,
    event_log,
    motor,
    recommendation,
    schedule_plan,
    waste_event,
)
from urjanetra.workflow.decisions import (
    STATUS_EVENT,
    Actor,
    Decision,
    InvalidTransition,
    RecStatus,
    current_params,
    decide,
    mark_done,
    status_as_of,
)
from urjanetra.workflow.events import append_event

Language = Literal["en", "hi"]
ReplyCode = Literal["1", "2", "3"]
ReplyOutcome = Literal[
    "approved",
    "rejected",
    "deferred",
    "done",
    "cannot_do",
    "help_requested",
    "reason_needed",
    "already_decided",
]
PLACEHOLDER = re.compile(r"{(\w+)}")

# Operators and maintenance staff read Hindi; the supervisor and the owner read English.
RECIPIENT_LANGUAGE: dict[str, Language] = {
    "operator": "hi",
    "maintenance": "hi",
    "supervisor": "en",
    "owner": "en",
}
# Which replies an alert takes: approvals (1 approve, 2 reject, 3 later) or operator work
# (1 done, 2 cannot do it now, 3 need help). The others are for information.
REPLY_KINDS: dict[str, Literal["approval", "operator"]] = {
    "recommendation_for_approval": "approval",
    "power_factor_for_approval": "approval",
    "plan_for_approval": "approval",
    "plan_for_approval_demand_response": "approval",
    "guardrail_drift": "approval",
    "left_running": "operator",
    "work_instruction": "operator",
}
APPROVAL_DECISIONS: dict[ReplyCode, Decision] = {"1": "approve", "2": "reject", "3": "later"}
# Who a reply to an approval message is recorded as, by the role the message went to.
APPROVERS: dict[str, Actor] = {
    "supervisor": Actor(role="supervisor", name="Supervisor (reply by message)"),
    "owner": Actor(role="owner", name="Owner (reply by message)"),
}
APPROVAL_OUTCOMES: dict[Decision, ReplyOutcome] = {
    "approve": "approved",
    "reject": "rejected",
    "later": "deferred",
}
ALARM_RULES = ("W-AIR-BREAK", "W-IDLE")
# A demand warning goes to the supervisor and the furnace operator, at most once an hour: while
# the power factor is low, several blocks in a row can head above the target.
DEMAND_WARNING_ROLES = ("supervisor", "operator")
DEMAND_WARNING_GAP_SECONDS = 3600
# Alerts are sent for anything that happened in the last day and has no alert yet, which
# catches decisions the autopilot makes after a window has been processed.
SCAN_BACK_SECONDS = 86_400


class TemplateError(ValueError):
    """A template or a value it needs is missing; the message names it."""


@dataclass(frozen=True)
class AlertRecord:
    id: int
    alert_type: str
    recipient_role: str
    language: str
    body: str


@dataclass(frozen=True)
class DeliveryResult:
    delivered: bool
    channel: str
    detail: str


class AlertChannel(Protocol):
    name: str

    def send(self, alert: AlertRecord) -> DeliveryResult: ...


class MockChannel:
    """Keeps messages in the database for the in-app preview; nothing leaves the server."""

    name = "mock"

    def send(self, alert: AlertRecord) -> DeliveryResult:
        return DeliveryResult(True, self.name, "Stored for the in-app preview.")


@dataclass(frozen=True)
class _LanguageFile:
    names: dict[str, str]
    situations: dict[str, str]
    states: dict[str, str]
    actions: dict[str, str]
    templates: dict[str, str]


@cache
def _language(lang: Language) -> _LanguageFile:
    text = resources.files("urjanetra.config").joinpath(f"alerts/{lang}.yaml").read_text("utf-8")
    document = yaml.safe_load(text)
    return _LanguageFile(**{key: dict(document[key]) for key in _LanguageFile.__annotations__})


def render(alert_type: str, lang: Language, values: Mapping[str, object]) -> str:
    """The alert's text in `lang`, with names translated and numbers in Indian style."""
    language = _language(lang)
    template = language.templates.get(_wording(alert_type, values))
    if template is None:
        raise TemplateError(f"there is no {lang} template for {alert_type}")
    needed = PLACEHOLDER.findall(template)
    missing = [name for name in needed if name not in values]
    if missing:
        raise TemplateError(f"{alert_type} needs a value for {', '.join(missing)}")
    return template.format(**{name: _format(name, values[name], language) for name in needed})


def _wording(alert_type: str, values: Mapping[str, object]) -> str:
    """The template for an alert. A repair that saves no energy must not promise "0 kWh"."""
    saving = values.get("kwh_per_day")
    if alert_type == "recommendation_for_approval" and isinstance(saving, int | float):
        return alert_type if round(saving) > 0 else "recommendation_without_saving"
    return alert_type


def create_alert(
    conn: Connection,
    *,
    alert_type: str,
    recipient_role: str,
    values: Mapping[str, object],
    ts: int,
    recommendation_id: int | None = None,
    event_id: int | None = None,
    channel_out: AlertChannel | None = None,
) -> int:
    """Render, store and send one alert in the recipient's language."""
    language = RECIPIENT_LANGUAGE[recipient_role]
    body = render(alert_type, language, values)
    sender = channel_out or MockChannel()
    result = conn.execute(
        insert(alert).values(
            type=alert_type,
            recommendation_id=recommendation_id,
            waste_event_id=event_id,
            recipient_role=recipient_role,
            language=language,
            channel=sender.name,
            body=body,
            values_json=json.dumps(dict(values)),
            sent_ts=ts,
        )
    )
    key = result.inserted_primary_key
    if key is None:
        raise RuntimeError("the database did not return the id of the new alert")
    alert_id = int(key[0])
    sender.send(AlertRecord(alert_id, alert_type, recipient_role, language, body))
    return alert_id


REPLY_CODES: dict[str, ReplyCode] = {"1": "1", "2": "2", "3": "3"}


def parse_reply_text(text: str) -> tuple[ReplyCode, str | None] | None:
    """The code and any reason in a typed reply such as "1" or "2 The crew is short"."""
    stripped = text.strip()
    code = REPLY_CODES.get(stripped[:1])
    rest = stripped[1:]
    # "12" is not a reply; the reason must be separated from the number.
    if code is None or (rest and not rest[0].isspace()):
        return None
    return code, rest.strip() or None


def latest_awaiting_alert(conn: Connection, roles: Sequence[str], until_ts: int) -> int | None:
    """The newest alert to these roles that takes a reply and has none yet, sent by `until_ts`."""
    row = conn.execute(
        select(alert.c.id)
        .where(
            alert.c.recipient_role.in_(roles),
            alert.c.type.in_(REPLY_KINDS),
            alert.c.recommendation_id.is_not(None),
            alert.c.reply_ts.is_(None),
            alert.c.sent_ts <= until_ts,
        )
        .order_by(alert.c.sent_ts.desc(), alert.c.id.desc())
        .limit(1)
    ).first()
    return None if row is None else int(row.id)


def handle_reply(
    conn: Connection, alert_id: int, code: ReplyCode, ts: int, reason: str | None = None
) -> ReplyOutcome:
    """Apply a numbered reply to an alert, through the dashboard's decision path."""
    row = conn.execute(select(alert).where(alert.c.id == alert_id)).mappings().first()
    if row is None:
        raise LookupError(f"there is no alert {alert_id}")
    kind = REPLY_KINDS.get(row["type"])
    rec_id = row["recommendation_id"]
    if kind is None or rec_id is None:
        raise ValueError("This alert is for information and does not take replies.")

    if kind == "approval":
        approver = APPROVERS.get(row["recipient_role"])
        if approver is None:
            raise ValueError("Only the supervisor or the owner can answer this message.")
        outcome = _approval_reply(conn, rec_id, code, ts, reason, approver)
    else:
        outcome = _operator_reply(conn, rec_id, code, ts)
    if outcome == "reason_needed":
        return outcome
    conn.execute(update(alert).where(alert.c.id == alert_id).values(reply_code=code, reply_ts=ts))
    append_event(
        conn,
        entity_type="alert",
        entity_id=alert_id,
        event_type="reply",
        ts_sim=ts,
        actor_role=row["recipient_role"],
        actor_name="Reply by message",
        payload={"code": code, "outcome": outcome},
    )
    return outcome


def send_alerts(conn: Connection, until_ts: int, channel_out: AlertChannel | None = None) -> int:
    """Send the alerts due for what happened up to `until_ts`; return how many were sent."""
    since = until_ts - SCAN_BACK_SECONDS
    sent = 0
    for event in conn.execute(
        select(waste_event, channel.c.code.label("code"))
        .join(channel, channel.c.id == waste_event.c.channel_id)
        .where(
            waste_event.c.rule_code.in_(ALARM_RULES),
            waste_event.c.detected_ts >= since,
            waste_event.c.detected_ts <= until_ts,
        )
        .order_by(waste_event.c.detected_ts)
    ).mappings():
        sent += _alarm_alert(conn, dict(event), channel_out)
    for event in conn.execute(
        select(waste_event)
        .where(
            waste_event.c.rule_code == "W-KVA",
            waste_event.c.detected_ts >= since,
            waste_event.c.detected_ts <= until_ts,
        )
        .order_by(waste_event.c.detected_ts)
    ).mappings():
        sent += _demand_alert(conn, dict(event), channel_out)
    for status_event in conn.execute(
        select(event_log.c.entity_id, event_log.c.ts_sim, event_log.c.payload_json)
        .where(
            event_log.c.entity_type == "recommendation",
            event_log.c.event_type == STATUS_EVENT,
            event_log.c.ts_sim >= since,
            event_log.c.ts_sim <= until_ts,
        )
        .order_by(event_log.c.ts_sim, event_log.c.id)
    ):
        status = RecStatus(json.loads(status_event.payload_json)["status"])
        sent += _status_alert(
            conn, status_event.entity_id, status, status_event.ts_sim, channel_out
        )
    return sent


def _alarm_alert(conn: Connection, event: dict[str, object], out: AlertChannel | None) -> int:
    """A basic alarm during learning (one per machine and day), or a left-running alert."""
    detected_ts = int(str(event["detected_ts"]))
    start_ts = int(str(event["start_ts"]))
    evidence = json.loads(str(event["evidence_json"]))
    values: dict[str, object] = {
        "machine": event["code"],
        "situation": "break" if is_working_day(day_index(start_ts)) else "non_working_day",
        "since": to_plant_time(start_ts).strftime("%H:%M"),
        "kw": evidence.get("kw", 0.0),
    }
    if day_index(detected_ts) <= LEARNING_DAYS:
        day_start = day_start_ts(day_index(detected_ts))
        already = conn.execute(
            select(alert.c.id)
            .join(waste_event, waste_event.c.id == alert.c.waste_event_id)
            .where(
                alert.c.type == "basic_alarm_info",
                waste_event.c.channel_id == event["channel_id"],
                alert.c.sent_ts >= day_start,
                alert.c.sent_ts < day_start + 86_400,
            )
        ).first()
        if already is not None:
            return 0
        return _send_once(
            conn,
            "basic_alarm_info",
            "supervisor",
            values,
            detected_ts,
            None,
            int(str(event["id"])),
            out,
        )
    if event["rule_code"] != "W-IDLE":
        # After learning, the compressor in breaks is fixed by the automatic rule A2.
        return 0
    rec_id = conn.execute(
        select(recommendation.c.id).where(
            recommendation.c.source_type == "waste_event",
            recommendation.c.source_id == event["id"],
        )
    ).scalar()
    values["inr_per_day"] = event["inr_per_day"]
    return _send_once(
        conn, "left_running", "operator", values, detected_ts, rec_id, int(str(event["id"])), out
    )


def _status_alert(
    conn: Connection, rec_id: int, status: RecStatus, ts: int, out: AlertChannel | None
) -> int:
    """An approval request when a recommendation is proposed; an instruction once approved."""
    rec = conn.execute(select(recommendation).where(recommendation.c.id == rec_id)).mappings().one()
    machine = rec["target"] if rec["target"] in _language("en").names else "PLANT"
    values: dict[str, object] = {"action": rec["action_code"], "machine": machine}
    sent = 0
    if status is RecStatus.PROPOSED and rec["source_type"] == "schedule_plan":
        sent += _plan_alert(conn, rec_id, ts, out)
    elif status is RecStatus.PROPOSED and rec["source_type"] == "guardrail":
        sent += _drift_alert(conn, rec_id, ts, out)
    elif status is RecStatus.PROPOSED and rec["action_code"] == "A12":
        sent += _power_factor_alert(conn, rec_id, values, ts, out)
    elif status is RecStatus.PROPOSED:
        values |= {
            "kwh_per_day": rec["expected_kwh_per_day"],
            "inr_per_day": rec["expected_inr_per_day"],
        }
        sent += _send_once(
            conn, "recommendation_for_approval", "supervisor", values, ts, rec_id, None, out
        )
        if rec["source_type"] == "health":
            sent += _health_alert(conn, dict(rec), ts, out)
    elif status is RecStatus.APPROVED:
        sent += _send_once(conn, "work_instruction", "operator", values, ts, rec_id, None, out)
    return sent


def _plan_alert(conn: Connection, rec_id: int, ts: int, out: AlertChannel | None) -> int:
    """Tomorrow's melting plan for the supervisor's approval."""
    plan_id = int(current_params(conn, rec_id)["plan_id"])
    plan = conn.execute(select(schedule_plan).where(schedule_plan.c.id == plan_id)).mappings().one()
    stored = json.loads(plan["plan_json"])
    values = {
        "plan_date": day_date(int(stored["day"])).strftime("%d.%m.%Y"),
        "peak_share_pct": 100 * plan["peak_share"],
        "habit_peak_share_pct": 100 * stored["habit_shares"]["peak"],
        "inr_per_day": plan["habit_cost_inr"] - plan["plan_cost_inr"],
    }
    request = stored.get("demand_response")
    if request is None:
        return _send_once(conn, "plan_for_approval", "supervisor", values, ts, rec_id, None, out)
    values |= {
        "limit_kw": request["limit_kw"],
        "start": _clock(request["start_minute"]),
        "end": _clock(request["end_minute"]),
    }
    return _send_once(
        conn, "plan_for_approval_demand_response", "supervisor", values, ts, rec_id, None, out
    )


def _power_factor_alert(
    conn: Connection, rec_id: int, values: dict[str, object], ts: int, out: AlertChannel | None
) -> int:
    """The supervisor's approval request for repairing the APFC panel, with the power factor."""
    evidence = _created_evidence(conn, rec_id)
    rec = conn.execute(select(recommendation).where(recommendation.c.id == rec_id)).mappings().one()
    values = values | {
        "power_factor": f"{evidence['power_factor']:.2f}",
        "target_power_factor": f"{evidence['target_power_factor']:.2f}",
        "inr_per_day": rec["expected_inr_per_day"],
    }
    return _send_once(
        conn, "power_factor_for_approval", "supervisor", values, ts, rec_id, None, out
    )


def _demand_alert(conn: Connection, event: dict[str, object], out: AlertChannel | None) -> int:
    """A warning that the current 15 minutes are heading above the maximum demand target."""
    detected_ts = int(str(event["detected_ts"]))
    recent = conn.execute(
        select(alert.c.id).where(
            alert.c.type == "demand_warning",
            alert.c.sent_ts > detected_ts - DEMAND_WARNING_GAP_SECONDS,
            alert.c.sent_ts <= detected_ts,
        )
    ).first()
    already_sent = conn.execute(
        select(alert.c.id).where(
            alert.c.type == "demand_warning", alert.c.waste_event_id == event["id"]
        )
    ).first()
    if recent is not None or already_sent is not None:
        return 0
    evidence = json.loads(str(event["evidence_json"]))
    block_end = int(str(event["start_ts"])) + 15 * 60
    values = {
        "block_end": to_plant_time(block_end).strftime("%H:%M"),
        "projected_kva": evidence["projected_kva"],
        "target_kva": evidence["target_kva"],
        "extra_charge_inr": evidence["extra_charge_inr"],
    }
    return sum(
        _send_once(
            conn, "demand_warning", role, values, detected_ts, None, int(str(event["id"])), out
        )
        for role in DEMAND_WARNING_ROLES
    )


def _clock(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def _health_alert(
    conn: Connection, rec: dict[str, object], ts: int, out: AlertChannel | None
) -> int:
    rec_id = int(str(rec["id"]))
    evidence = _created_evidence(conn, rec_id)
    levels = conn.execute(
        select(motor.c.warn_mm_s, motor.c.alarm_mm_s).where(motor.c.id == rec["target"])
    ).one()
    vib = float(evidence.get("vib_median_mm_s", 0.0))
    values = {
        "machine": rec["target"],
        "score": evidence.get("health_score", 0.0),
        "state": "alarm" if vib >= levels.alarm_mm_s else "warning",
        "vib_mm_s": vib,
        "warn_mm_s": levels.warn_mm_s,
    }
    return _send_once(conn, "machine_health_warning", "maintenance", values, ts, rec_id, None, out)


def _drift_alert(conn: Connection, rec_id: int, ts: int, out: AlertChannel | None) -> int:
    """The guardrail's request to revert a change, with the rejection rate that drifted."""
    evidence = _created_evidence(conn, rec_id)
    values = {
        "reject_rate_pct": 100 * evidence["reject_rate"],
        "usual_reject_rate_pct": 100 * evidence["reject_reference"],
        "days": evidence["window_days"],
        "action": "A11",
    }
    # The owner is told about a quality problem too, and may answer it (DESIGN.md section 11).
    return sum(
        _send_once(conn, "guardrail_drift", role, values, ts, rec_id, None, out)
        for role in ("supervisor", "owner")
    )


def _created_evidence(conn: Connection, rec_id: int) -> dict[str, float]:
    """The evidence a recommendation was created with."""
    payload_json = conn.execute(
        select(event_log.c.payload_json).where(
            event_log.c.entity_type == "recommendation",
            event_log.c.entity_id == rec_id,
            event_log.c.event_type == "created",
        )
    ).scalar_one_or_none()
    if payload_json is None:
        return {}
    evidence: dict[str, float] = json.loads(payload_json).get("evidence", {})
    return evidence


def _send_once(
    conn: Connection,
    alert_type: str,
    recipient_role: str,
    values: Mapping[str, object],
    ts: int,
    rec_id: int | None,
    event_id: int | None,
    out: AlertChannel | None,
) -> int:
    """Send the alert unless the same one went to the same person already."""
    same_subject = and_(
        alert.c.recommendation_id == rec_id
        if rec_id is not None
        else alert.c.recommendation_id.is_(None),
        alert.c.waste_event_id == event_id
        if event_id is not None
        else alert.c.waste_event_id.is_(None),
    )
    exists = conn.execute(
        select(alert.c.id).where(
            alert.c.type == alert_type, alert.c.recipient_role == recipient_role, same_subject
        )
    ).first()
    if exists is not None:
        return 0
    create_alert(
        conn,
        alert_type=alert_type,
        recipient_role=recipient_role,
        values=values,
        ts=ts,
        recommendation_id=rec_id,
        event_id=event_id,
        channel_out=out,
    )
    return 1


def _approval_reply(
    conn: Connection,
    rec_id: int,
    code: ReplyCode,
    ts: int,
    reason: str | None,
    approver: Actor,
) -> ReplyOutcome:
    allowed = {RecStatus.PROPOSED, RecStatus.INFORMED} if code == "2" else {RecStatus.PROPOSED}
    if status_as_of(conn, rec_id, ts) not in allowed:
        return "already_decided"
    if code == "2" and not (reason and reason.strip()):
        return "reason_needed"
    decision = APPROVAL_DECISIONS[code]
    try:
        decide(conn, rec_id, decision, approver, ts, reason)
    except InvalidTransition:
        return "already_decided"
    return APPROVAL_OUTCOMES[decision]


def _operator_reply(conn: Connection, rec_id: int, code: ReplyCode, ts: int) -> ReplyOutcome:
    if code == "2":
        return "cannot_do"
    if code == "3":
        return "help_requested"
    try:
        mark_done(conn, rec_id, Actor(role="operator", name="Operator (reply by message)"), ts)
    except InvalidTransition:
        return "already_decided"
    return "done"


def _format(name: str, value: object, language: _LanguageFile) -> str:
    tables = {
        "machine": language.names,
        "situation": language.situations,
        "state": language.states,
        "action": language.actions,
    }
    if name in tables:
        text = tables[name].get(str(value))
        if text is None:
            raise TemplateError(f"there is no wording for {name} {value!r}")
        return text
    if isinstance(value, bool) or not isinstance(value, int | float):
        return str(value)
    if name.startswith("inr_") or name.endswith("_inr"):
        return format_inr(value)
    if name.endswith("_pct"):
        return f"{format_number_in(value, 1)}%"
    return format_number_in(value, 1 if name.endswith("_mm_s") else 0)
