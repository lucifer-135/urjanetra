"""Waste events found up to the sim clock."""

import json
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import or_, select

from urjanetra.api.deps import Conn
from urjanetra.api.errors import ERROR_RESPONSES, ApiError
from urjanetra.api.schemas import WasteEventInfo
from urjanetra.runtime.clock import SimClock
from urjanetra.store.tables import channel, waste_event

router = APIRouter(prefix="/api/events", tags=["events"], responses=ERROR_RESPONSES)


@router.get("", response_model=list[WasteEventInfo])
def list_events(
    conn: Conn,
    from_ts: Annotated[int | None, Query(alias="from")] = None,
    to_ts: Annotated[int | None, Query(alias="to")] = None,
    as_of: int | None = None,
) -> list[WasteEventInfo]:
    """Events detected by the sim clock (or `as_of`) and active at some time in [from, to)."""
    if from_ts is not None and to_ts is not None and to_ts <= from_ts:
        raise ApiError(422, "The end of the range must be after its start.")
    until = as_of if as_of is not None else SimClock(conn).now()
    query = (
        select(waste_event, channel.c.code.label("channel_code"))
        .outerjoin(channel, channel.c.id == waste_event.c.channel_id)
        .where(waste_event.c.detected_ts <= until)
        .order_by(waste_event.c.detected_ts, waste_event.c.id)
    )
    if from_ts is not None:
        query = query.where(or_(waste_event.c.end_ts.is_(None), waste_event.c.end_ts > from_ts))
    if to_ts is not None:
        query = query.where(waste_event.c.start_ts < to_ts)
    return [
        WasteEventInfo(
            id=row["id"],
            rule_code=row["rule_code"],
            channel=row["channel_code"],
            start_ts=row["start_ts"],
            detected_ts=row["detected_ts"],
            # An event that ended after the clock was still going on at that time.
            end_ts=row["end_ts"] if row["end_ts"] is not None and row["end_ts"] <= until else None,
            kwh_per_day=row["kwh_per_day"],
            inr_per_day=row["inr_per_day"],
            confidence=row["confidence"],
            evidence=json.loads(row["evidence_json"]),
        )
        for row in conn.execute(query).mappings()
    ]
