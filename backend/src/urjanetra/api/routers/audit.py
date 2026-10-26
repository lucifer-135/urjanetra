"""The event log: every recommendation change, with who made it and when."""

import json
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import func, select

from urjanetra.api.deps import Conn
from urjanetra.api.errors import ERROR_RESPONSES, ApiError
from urjanetra.api.schemas import AuditChain, AuditEvent
from urjanetra.runtime.clock import SimClock
from urjanetra.store.tables import event_log
from urjanetra.workflow.events import verify_chain

router = APIRouter(prefix="/api/audit", tags=["audit"], responses=ERROR_RESPONSES)


@router.get("", response_model=list[AuditEvent])
def list_audit(
    conn: Conn,
    from_ts: Annotated[int | None, Query(alias="from")] = None,
    to_ts: Annotated[int | None, Query(alias="to")] = None,
    entity_type: str | None = None,
    as_of: int | None = None,
) -> list[AuditEvent]:
    """Events recorded by the sim clock (or `as_of`), in [from, to) when given, oldest first."""
    if from_ts is not None and to_ts is not None and to_ts <= from_ts:
        raise ApiError(422, "The end of the range must be after its start.")
    until = as_of if as_of is not None else SimClock(conn).now()
    query = select(event_log).where(event_log.c.ts_sim <= until)
    if from_ts is not None:
        query = query.where(event_log.c.ts_sim >= from_ts)
    if to_ts is not None:
        query = query.where(event_log.c.ts_sim < to_ts)
    if entity_type is not None:
        query = query.where(event_log.c.entity_type == entity_type)
    rows = conn.execute(query.order_by(event_log.c.ts_sim, event_log.c.id)).mappings()
    return [audit_event(dict(row)) for row in rows]


@router.get("/chain", response_model=AuditChain)
def check_chain(conn: Conn) -> AuditChain:
    """Whether the event log is unchanged since it was written, from its hash chain (F18)."""
    events = conn.execute(select(func.count()).select_from(event_log)).scalar_one()
    return AuditChain(events=events, intact=verify_chain(conn))


def audit_event(row: dict[str, object]) -> AuditEvent:
    return AuditEvent.model_validate(
        {
            **{key: row[key] for key in AuditEvent.model_fields if key in row},
            "payload": json.loads(str(row["payload_json"])),
        }
    )
