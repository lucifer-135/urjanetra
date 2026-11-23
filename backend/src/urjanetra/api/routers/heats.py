"""Furnace heats tapped in a time range."""

from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import select

from urjanetra.api.deps import Conn
from urjanetra.api.errors import ERROR_RESPONSES, ApiError
from urjanetra.api.schemas import HeatInfo
from urjanetra.domain.melting import superheat_kwh
from urjanetra.runtime.clock import SimClock
from urjanetra.store.tables import heat

router = APIRouter(prefix="/api/heats", tags=["heats"], responses=ERROR_RESPONSES)


@router.get("", response_model=list[HeatInfo])
def list_heats(
    conn: Conn,
    from_ts: Annotated[int, Query(alias="from")],
    to_ts: Annotated[int, Query(alias="to")],
    as_of: int | None = None,
) -> list[HeatInfo]:
    if to_ts <= from_ts:
        raise ApiError(422, "The end of the range must be after its start.")
    until = min(to_ts, as_of if as_of is not None else SimClock(conn).now())
    rows = conn.execute(
        select(heat)
        .where(heat.c.tap_ts >= from_ts, heat.c.tap_ts < until)
        .order_by(heat.c.start_ts)
    ).mappings()
    return [
        HeatInfo(
            id=row["id"],
            furnace=row["furnace_code"],
            alloy=row["alloy"],
            charge_t=row["charge_t"],
            liquid_t=row["liquid_t"],
            start_ts=row["start_ts"],
            tap_ts=row["tap_ts"],
            melt_min=row["melt_min"],
            hold_min=row["hold_min"],
            lid_open_min=row["lid_open_min"],
            kwh=row["kwh"],
            kwh_per_t=row["kwh"] / row["liquid_t"] if row["liquid_t"] else 0.0,
            tap_temp_c=row["tap_temp_c"],
            scrap_grade=row["scrap_grade"],
            superheat_kwh=superheat_kwh(row["charge_t"], row["alloy"], row["tap_temp_c"]),
        )
        for row in rows
    ]
