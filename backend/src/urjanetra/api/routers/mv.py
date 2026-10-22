"""Verified savings: each verified day, and the totals over counted days, cut at the sim clock."""

import datetime as dt
import json

from fastapi import APIRouter
from sqlalchemy import Connection, func, select

from urjanetra.analytics.baseline import holdout_stats
from urjanetra.analytics.kpis import shift_kpis
from urjanetra.analytics.mv import GuardrailState, counted_flags, last_verified_day
from urjanetra.api.deps import Conn, Context
from urjanetra.api.errors import ERROR_RESPONSES
from urjanetra.api.schemas import GuardrailInfo, ModelQuality, MvDayInfo, MvSummary
from urjanetra.domain.time import LEARNING_DAYS, day_date, day_start_ts
from urjanetra.runtime.clock import SimClock
from urjanetra.store.tables import guardrail_day, mv_day

router = APIRouter(prefix="/api/mv", tags=["mv"], responses=ERROR_RESPONSES)


@router.get("/days", response_model=list[MvDayInfo])
def list_days(conn: Conn, as_of: int | None = None) -> list[MvDayInfo]:
    """Each production date verified by the sim clock (or `as_of`), with its guardrail state."""
    return _verified_days(conn, as_of if as_of is not None else SimClock(conn).now())


@router.get("/summary", response_model=MvSummary)
def summary(ctx: Context, as_of: int | None = None) -> MvSummary:
    """Savings over counted days, the latest guardrail state and the baseline's accuracy."""
    now = as_of if as_of is not None else SimClock(ctx.conn).now()
    days = _verified_days(ctx.conn, now)
    counted = [day for day in days if day.counted]
    model_quality = None
    # The baseline exists once the learning phase has ended.
    if now >= day_start_ts(LEARNING_DAYS + 1):
        stats = holdout_stats(shift_kpis(ctx.conn, ctx.plant, 1, LEARNING_DAYS, until_ts=now))
        model_quality = ModelQuality(
            r2=stats.r2, cv_rmse=stats.cv_rmse, nmbe=stats.nmbe, days=stats.n
        )
    latest = days[-1] if days else None
    return MvSummary(
        first_date=days[0].date if days else None,
        last_date=None if latest is None else latest.date,
        verified_days=len(days),
        counted_days=len(counted),
        avoided_kwh=sum(day.avoided_kwh for day in counted),
        energy_saving_inr=sum(day.energy_saving_inr for day in counted),
        tod_saving_inr=sum(day.tod_saving_inr for day in counted),
        kg_co2_avoided=sum(day.kg_co2_avoided for day in counted),
        guardrail=(
            None
            if latest is None
            else GuardrailInfo(date=latest.date, state=latest.state, reasons=latest.reasons)
        ),
        model_quality=model_quality,
    )


def _verified_days(conn: Connection, now: int) -> list[MvDayInfo]:
    last_date = day_date(last_verified_day(now)).isoformat()
    totals = {
        row.date: row
        for row in conn.execute(
            select(
                mv_day.c.date,
                func.sum(mv_day.c.adjusted_baseline_kwh).label("adjusted_baseline_kwh"),
                func.sum(mv_day.c.actual_kwh).label("actual_kwh"),
                func.sum(mv_day.c.avoided_kwh).label("avoided_kwh"),
                func.sum(mv_day.c.energy_saving_inr).label("energy_saving_inr"),
                func.sum(mv_day.c.tod_saving_inr).label("tod_saving_inr"),
                func.sum(mv_day.c.kg_co2_avoided).label("kg_co2_avoided"),
            )
            .where(mv_day.c.date <= last_date)
            .group_by(mv_day.c.date)
        )
    }
    guardrails = conn.execute(
        select(guardrail_day)
        .where(guardrail_day.c.date <= last_date)
        .order_by(guardrail_day.c.date)
    ).all()
    # Later checks count earlier days, so counting is worked out from the checks known at `now`.
    counted = counted_flags(
        [(dt.date.fromisoformat(row.date), GuardrailState(row.state)) for row in guardrails]
    )
    days = []
    for row in guardrails:
        total = totals[row.date]
        days.append(
            MvDayInfo(
                date=dt.date.fromisoformat(row.date),
                state=row.state,
                reasons=json.loads(row.reasons_json),
                output_ratio=row.output_ratio,
                reject_rate=row.reject_rate,
                reject_reference=row.reject_reference,
                adjusted_baseline_kwh=total.adjusted_baseline_kwh,
                actual_kwh=total.actual_kwh,
                avoided_kwh=total.avoided_kwh,
                energy_saving_inr=total.energy_saving_inr,
                tod_saving_inr=total.tod_saving_inr,
                kg_co2_avoided=total.kg_co2_avoided,
                counted=counted[dt.date.fromisoformat(row.date)],
            )
        )
    return days
