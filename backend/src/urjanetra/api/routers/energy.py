"""Power by channel over a time range, downsampled so long ranges stay small."""

from typing import Annotated, Literal

from fastapi import APIRouter, Query
from sqlalchemy import Connection, func, select

from urjanetra.api.deps import Conn
from urjanetra.api.errors import ERROR_RESPONSES, ApiError
from urjanetra.api.schemas import EnergySeries, EnergySeriesResponse
from urjanetra.ingest.rollup import INTERVAL_SECONDS
from urjanetra.runtime.clock import SimClock
from urjanetra.store.tables import channel, interval_15min, reading_1min

router = APIRouter(prefix="/api/energy", tags=["energy"], responses=ERROR_RESPONSES)

DAY_SECONDS = 86_400
HOUR_SECONDS = 3_600
Resolution = Literal["1m", "15m", "1h"]


@router.get("/series", response_model=EnergySeriesResponse)
def energy_series(
    conn: Conn,
    from_ts: Annotated[int, Query(alias="from")],
    to_ts: Annotated[int, Query(alias="to")],
    channels: str | None = None,
    as_of: int | None = None,
) -> EnergySeriesResponse:
    """1-minute data for up to a day, 15-minute data up to a week, hourly beyond that.

    Data stops at the sim clock (or `as_of`), so Story mode never shows the future.
    """
    if to_ts <= from_ts:
        raise ApiError(422, "The end of the range must be after its start.")
    channel_ids = {code: id_ for code, id_ in conn.execute(select(channel.c.code, channel.c.id))}
    codes = list(channel_ids) if channels is None else [c.strip() for c in channels.split(",")]
    unknown = [code for code in codes if code not in channel_ids]
    if unknown:
        raise ApiError(422, f"Unknown channel {', '.join(unknown)}.")
    until = min(to_ts, as_of if as_of is not None else SimClock(conn).now())

    span = to_ts - from_ts
    resolution: Resolution = (
        "1m" if span <= DAY_SECONDS else "15m" if span <= 7 * DAY_SECONDS else "1h"
    )
    rows = _points(conn, resolution, [channel_ids[code] for code in codes], from_ts, until)
    by_id: dict[int, EnergySeries] = {
        channel_ids[code]: EnergySeries(channel=code, ts=[], kw=[]) for code in codes
    }
    for channel_id, ts, kw in rows:
        by_id[channel_id].ts.append(ts)
        by_id[channel_id].kw.append(round(kw, 3))
    return EnergySeriesResponse(
        resolution=resolution, from_ts=from_ts, to_ts=to_ts, series=list(by_id.values())
    )


def _points(
    conn: Connection, resolution: Resolution, channel_ids: list[int], from_ts: int, until: int
) -> list[tuple[int, int, float]]:
    if resolution == "1m":
        query = (
            select(reading_1min.c.channel_id, reading_1min.c.ts, reading_1min.c.kw)
            .where(
                reading_1min.c.channel_id.in_(channel_ids),
                reading_1min.c.ts >= from_ts,
                reading_1min.c.ts < until,
            )
            .order_by(reading_1min.c.channel_id, reading_1min.c.ts)
        )
    else:
        bucket_seconds = INTERVAL_SECONDS if resolution == "15m" else HOUR_SECONDS
        bucket = interval_15min.c.ts_start - interval_15min.c.ts_start % bucket_seconds
        # Only complete 15-minute intervals are shown.
        query = (
            select(interval_15min.c.channel_id, bucket, func.avg(interval_15min.c.kw_avg))
            .where(
                interval_15min.c.channel_id.in_(channel_ids),
                interval_15min.c.ts_start >= from_ts,
                interval_15min.c.ts_start + INTERVAL_SECONDS <= until,
            )
            .group_by(interval_15min.c.channel_id, bucket)
            .order_by(interval_15min.c.channel_id, bucket)
        )
    return [(int(cid), int(ts), float(kw)) for cid, ts, kw in conn.execute(query)]
