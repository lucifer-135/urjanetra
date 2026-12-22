"""Alert messages as the recipients received them, and numbered replies to them."""

import json
from typing import Literal

from fastapi import APIRouter
from sqlalchemy import select

from urjanetra.api.deps import Conn, Context
from urjanetra.api.errors import ERROR_RESPONSES, ApiError
from urjanetra.api.schemas import (
    AlertInfo,
    AlertReplyRequest,
    AlertReplyResponse,
    RecStatusName,
)
from urjanetra.domain.time import to_plant_time
from urjanetra.runtime.clock import SimClock
from urjanetra.runtime.pipeline import RuntimeContext
from urjanetra.store.tables import alert
from urjanetra.workflow.alerts import (
    REPLY_KINDS,
    ReplyCode,
    ReplyOutcome,
    handle_reply,
    render,
    send_alerts,
)
from urjanetra.workflow.decisions import status_as_of

router = APIRouter(prefix="/api/alerts", tags=["alerts"], responses=ERROR_RESPONSES)

OUTCOME_MESSAGES: dict[ReplyOutcome, str] = {
    "approved": "Approved. The operator has been sent the instruction.",
    "rejected": "Rejected. Your reason has been saved.",
    "deferred": "Postponed. This will return at the start of the next shift.",
    "done": "Marked as done at {time}.",
    "cannot_do": "Noted: it cannot be done now. The supervisor will see this.",
    "help_requested": "Help requested. The supervisor will see this.",
    "reason_needed": "Please send the reason for rejecting.",
    "already_decided": "This was already decided. No change was made.",
}


@router.get("", response_model=list[AlertInfo])
def list_alerts(
    conn: Conn,
    lang: Literal["en", "hi"] | None = None,
    role: str | None = None,
    as_of: int | None = None,
) -> list[AlertInfo]:
    """Alerts sent by the sim clock (or `as_of`), newest first, in `lang` or as sent."""
    until = as_of if as_of is not None else SimClock(conn).now()
    query = select(alert).where(alert.c.sent_ts <= until)
    if role is not None:
        query = query.where(alert.c.recipient_role == role)
    rows = conn.execute(query.order_by(alert.c.sent_ts.desc(), alert.c.id.desc())).mappings().all()
    statuses: dict[int, RecStatusName] = {
        rec_id: status_as_of(conn, rec_id, until).value
        for rec_id in {row["recommendation_id"] for row in rows} - {None}
    }
    alerts = []
    for row in rows:
        language = lang or row["language"]
        body = (
            row["body"]
            if language == row["language"]
            else render(row["type"], language, json.loads(row["values_json"]))
        )
        replied = row["reply_ts"] is not None and row["reply_ts"] <= until
        alerts.append(
            AlertInfo(
                id=row["id"],
                alert_type=row["type"],
                recipient_role=row["recipient_role"],
                sent_language=row["language"],
                language=language,
                body=body,
                sent_ts=row["sent_ts"],
                recommendation_id=row["recommendation_id"],
                recommendation_status=statuses.get(row["recommendation_id"]),
                waste_event_id=row["waste_event_id"],
                reply_kind=REPLY_KINDS.get(row["type"], "none"),
                reply_code=row["reply_code"] if replied else None,
                reply_ts=row["reply_ts"] if replied else None,
            )
        )
    return alerts


@router.post("/{alert_id}/reply", response_model=AlertReplyResponse)
def post_reply(alert_id: int, request: AlertReplyRequest, ctx: Context) -> AlertReplyResponse:
    """A numbered reply, as if sent from the phone, at the sim clock (Live mode only)."""
    return apply_reply(ctx, alert_id, request.code, request.reason)


def apply_reply(
    ctx: RuntimeContext, alert_id: int, code: ReplyCode, reason: str | None
) -> AlertReplyResponse:
    """Apply a reply from the preview or from WhatsApp, and send the alerts it leads to."""
    clock = SimClock(ctx.conn)
    if clock.mode() != "live":
        raise ApiError(409, "Replies change the plant, so they need Live mode.")
    now = clock.now()
    try:
        outcome = handle_reply(ctx.conn, alert_id, code, now, reason)
    except LookupError as error:
        raise ApiError(404, f"There is no alert {alert_id}.") from error
    except ValueError as error:
        raise ApiError(422, str(error)) from error
    send_alerts(ctx.conn, now, ctx.alert_channel)
    message = OUTCOME_MESSAGES[outcome].format(time=to_plant_time(now).strftime("%H:%M"))
    return AlertReplyResponse(outcome=outcome, message=message)
