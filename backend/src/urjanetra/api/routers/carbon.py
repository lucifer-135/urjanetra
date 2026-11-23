"""Carbon ledger (PRD.md F18): a period's Scope 1 and 2 emissions and the weekly intensity."""

import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Query

from urjanetra.analytics.carbon import (
    DIESEL_KG_PER_LITRE,
    carbon_summary,
    heat_carbon,
    product_carbon,
    weekly_intensity,
)
from urjanetra.api.deps import Context
from urjanetra.api.errors import ERROR_RESPONSES, ApiError
from urjanetra.api.schemas import CarbonReport, CarbonWeekInfo, ProductCarbonInfo
from urjanetra.domain.time import SIM_DAY_1, day_index
from urjanetra.runtime.clock import SimClock

router = APIRouter(prefix="/api/carbon", tags=["carbon"], responses=ERROR_RESPONSES)


@router.get("", response_model=CarbonReport)
def carbon_report(
    ctx: Context,
    from_date: Annotated[dt.date, Query(alias="from")],
    to_date: Annotated[dt.date, Query(alias="to")],
    diesel_litres: Annotated[float, Query(ge=0)] = 0.0,
    as_of: int | None = None,
) -> CarbonReport:
    """Emissions of the days from `from` to `to`, cut at the sim clock (or `as_of`).

    A period that reaches outside the story is cut to it, so a calendar month can be asked for.
    """
    from_day, to_day = story_day_range(ctx.scenario.days, from_date, to_date)
    now = as_of if as_of is not None else SimClock(ctx.conn).now()
    summary = carbon_summary(ctx.conn, ctx.plant, from_day, to_day, now, diesel_litres)
    weeks = weekly_intensity(ctx.conn, ctx.plant, min(day_index(now), ctx.scenario.days), now)
    products = product_carbon(
        heat_carbon(ctx.conn, ctx.plant, from_day, to_day, now), diesel_litres
    )
    return CarbonReport(
        from_date=summary.from_date,
        to_date=summary.to_date,
        kwh=summary.kwh,
        liquid_t=summary.liquid_t,
        good_t=summary.good_t,
        diesel_litres=diesel_litres,
        scope1_kg=summary.scope1_kg,
        scope2_kg=summary.scope2_kg,
        kg_per_t=summary.kg_per_t,
        emission_kg_per_kwh=ctx.plant.emission_kg_per_kwh,
        diesel_kg_per_litre=DIESEL_KG_PER_LITRE,
        weeks=[
            CarbonWeekInfo(week=week.week, from_date=week.from_date, kg_per_t=week.kg_per_t)
            for week in weeks
        ],
        products=[
            ProductCarbonInfo(
                alloy=product.alloy,
                heats=product.heats,
                liquid_t=product.liquid_t,
                good_t=product.good_t,
                melting_kwh=product.melting_kwh,
                shared_kwh=product.shared_kwh,
                scope1_kg=product.scope1_kg,
                scope2_kg=product.scope2_kg,
                kg_per_good_t=product.kg_per_good_t,
                kwh_per_good_t=product.kwh_per_good_t,
            )
            for product in products
        ],
    )


def story_day_range(story_days: int, from_date: dt.date, to_date: dt.date) -> tuple[int, int]:
    """The story's day numbers for a period, cut to the story's own days."""
    if to_date < from_date:
        raise ApiError(422, "The end of the period must not be before its start.")
    from_day = max((from_date - SIM_DAY_1).days + 1, 1)
    to_day = min((to_date - SIM_DAY_1).days + 1, story_days)
    if from_day > to_day:
        raise ApiError(422, "The period has no days of the story.")
    return from_day, to_day
