"""Motor health and motor tag readings, cut at the sim clock."""

import datetime as dt
import json
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import func, select

from urjanetra.api.deps import Conn
from urjanetra.api.errors import ERROR_RESPONSES, ApiError
from urjanetra.api.schemas import MachineHealthInfo, MachineSeries, MotorHealthDay
from urjanetra.domain.time import day_date, day_index
from urjanetra.runtime.clock import SimClock
from urjanetra.store.tables import channel, motor, motor_health, motor_reading, reading_1min

router = APIRouter(prefix="/api/machines", tags=["machines"], responses=ERROR_RESPONSES)

HISTORY_DAYS = 14
MAX_SERIES_DAYS = 31
DAY_SECONDS = 86_400
TAG_SECONDS = 600


@router.get("", response_model=list[MachineHealthInfo])
def list_machines(conn: Conn, as_of: int | None = None) -> list[MachineHealthInfo]:
    """Each motor with its health over the last 14 days assessed by the sim clock (or `as_of`)."""
    now = as_of if as_of is not None else SimClock(conn).now()
    # A day's health is assessed when the day ends.
    last_day = day_index(now) - 1
    first_date = day_date(last_day - HISTORY_DAYS + 1).isoformat()
    last_date = day_date(last_day).isoformat()
    history: dict[str, list[MotorHealthDay]] = {}
    for row in conn.execute(
        select(motor_health)
        .where(motor_health.c.date.between(first_date, last_date))
        .order_by(motor_health.c.date)
    ).mappings():
        evidence = json.loads(row["evidence_json"])
        history.setdefault(row["motor_id"], []).append(
            MotorHealthDay(
                date=dt.date.fromisoformat(row["date"]),
                score=row["health_score"],
                state=row["state"],
                days_to_alarm=row["days_to_alarm"],
                vib_median_mm_s=evidence.get("vib_median_mm_s"),
            )
        )
    motors = conn.execute(
        select(motor, channel.c.code.label("channel_code"))
        .join(channel, channel.c.id == motor.c.channel_id)
        .order_by(motor.c.id)
    ).mappings()
    return [
        MachineHealthInfo(
            motor_id=row["id"],
            name=row["name"],
            channel=row["channel_code"],
            warn_mm_s=row["warn_mm_s"],
            alarm_mm_s=row["alarm_mm_s"],
            latest=history[row["id"]][-1] if history.get(row["id"]) else None,
            history=history.get(row["id"], []),
        )
        for row in motors
    ]


@router.get("/{motor_id}/series", response_model=MachineSeries)
def machine_series(
    conn: Conn,
    motor_id: str,
    from_ts: Annotated[int, Query(alias="from")],
    to_ts: Annotated[int, Query(alias="to")],
    as_of: int | None = None,
) -> MachineSeries:
    """Vibration, temperature and power at each 10-minute tag reading, up to the sim clock."""
    if to_ts <= from_ts:
        raise ApiError(422, "The end of the range must be after its start.")
    if to_ts - from_ts > MAX_SERIES_DAYS * DAY_SECONDS:
        raise ApiError(422, f"The range can be at most {MAX_SERIES_DAYS} days.")
    channel_id = conn.execute(
        select(motor.c.channel_id).where(motor.c.id == motor_id)
    ).scalar_one_or_none()
    if channel_id is None:
        raise ApiError(404, f"There is no motor {motor_id}.")
    until = min(to_ts, as_of if as_of is not None else SimClock(conn).now())
    tags = conn.execute(
        select(motor_reading.c.ts, motor_reading.c.vib_mm_s, motor_reading.c.temp_c)
        .where(
            motor_reading.c.motor_id == motor_id,
            motor_reading.c.ts >= from_ts,
            motor_reading.c.ts < until,
        )
        .order_by(motor_reading.c.ts)
    ).all()
    slot = (reading_1min.c.ts - reading_1min.c.ts % TAG_SECONDS).label("slot")
    load = dict(
        conn.execute(
            select(slot, func.avg(reading_1min.c.kw))
            .where(
                reading_1min.c.channel_id == channel_id,
                reading_1min.c.ts >= from_ts,
                reading_1min.c.ts < until,
            )
            .group_by(slot)
        ).all()
    )
    return MachineSeries(
        motor_id=motor_id,
        ts=[ts for ts, _, _ in tags],
        vib_mm_s=[vib for _, vib, _ in tags],
        temp_c=[temp for _, _, temp in tags],
        kw=[round(float(load.get(ts, 0.0)), 3) for ts, _, _ in tags],
    )
