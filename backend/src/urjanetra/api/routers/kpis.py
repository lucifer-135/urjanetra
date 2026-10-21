"""Shift KPIs and period summaries, cut at the sim clock so Story mode never shows the future."""

from dataclasses import asdict
from typing import Annotated, Literal

from fastapi import APIRouter, Query

from urjanetra.analytics.kpis import period_summary, shift_kpis
from urjanetra.api.deps import Context
from urjanetra.api.errors import ERROR_RESPONSES, ApiError
from urjanetra.api.schemas import KpiSummaryResponse, ShiftKpiRow
from urjanetra.domain.time import day_index, day_start_ts
from urjanetra.runtime.clock import SimClock

router = APIRouter(prefix="/api/kpis", tags=["kpis"], responses=ERROR_RESPONSES)

Period = Literal["today", "week", "month"]
# Simulated weeks and months are blocks of 7 and 28 days counted from day 1.
PERIOD_DAYS: dict[Period, int] = {"today": 1, "week": 7, "month": 28}


@router.get("/shifts", response_model=list[ShiftKpiRow])
def list_shift_kpis(
    ctx: Context,
    from_day: Annotated[int, Query(ge=1)],
    to_day: Annotated[int, Query(ge=1)],
    as_of: int | None = None,
) -> list[ShiftKpiRow]:
    """Shifts of days from_day to to_day that ended by the sim clock (or `as_of`)."""
    if to_day < from_day:
        raise ApiError(422, "The last day must not be before the first day.")
    until = as_of if as_of is not None else SimClock(ctx.conn).now()
    frame = shift_kpis(ctx.conn, ctx.plant, from_day, to_day, until_ts=until)
    records = frame.astype(object).where(frame.notna(), None).to_dict("records")
    return [ShiftKpiRow.model_validate(record) for record in records]


@router.get("/summary", response_model=KpiSummaryResponse)
def kpi_summary(ctx: Context, period: Period, as_of: int | None = None) -> KpiSummaryResponse:
    """Today, this week or this month, up to the sim clock (or `as_of`)."""
    now = as_of if as_of is not None else SimClock(ctx.conn).now()
    # The clock marks the end of the simulated data, so the current day is the last minute's day.
    day = max(1, day_index(now - 60))
    length = PERIOD_DAYS[period]
    first_day = day - (day - 1) % length
    to_ts = min(day_start_ts(first_day + length), now)
    summary = period_summary(ctx.conn, ctx.plant, ctx.tariff, day_start_ts(first_day), to_ts)
    return KpiSummaryResponse(period=period, **asdict(summary))
