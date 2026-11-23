"""Upgrade options (PRD.md F24): retrofits and rooftop solar with a battery, as a first look."""

from typing import Annotated

from fastapi import APIRouter, Query

from urjanetra.analytics.upgrades import (
    group_energy,
    incomer_slots,
    per_year,
    retrofit_option,
    simulate_solar,
)
from urjanetra.api.deps import Context
from urjanetra.api.errors import ERROR_RESPONSES, ApiError
from urjanetra.api.schemas import (
    BatteryAssumptionsInfo,
    RetrofitInfo,
    SolarAssumptionsInfo,
    SolarOptionInfo,
    UpgradesInfo,
)
from urjanetra.domain.config import load_upgrade_config
from urjanetra.domain.time import day_date, day_index
from urjanetra.runtime.clock import SimClock

router = APIRouter(prefix="/api/upgrades", tags=["upgrades"], responses=ERROR_RESPONSES)

# The options are priced from the last four weeks, so they follow the plant as it runs now.
PERIOD_DAYS = 28
SLOTS_PER_DAY = 96


@router.get("", response_model=UpgradesInfo)
def list_upgrades(ctx: Context, as_of: int | None = None) -> UpgradesInfo:
    """Each retrofit's yearly saving and payback, from the last 28 full days of meter data."""
    now = as_of if as_of is not None else SimClock(ctx.conn).now()
    from_day, to_day = _period(now, ctx.scenario.days)
    config = load_upgrade_config()
    energy = group_energy(ctx.conn, ctx.plant, from_day, to_day, now)
    days = to_day - from_day + 1
    options = [
        retrofit_option(spec, *energy.get(spec.group, (0.0, 0.0)), days)
        for spec in config.retrofits
    ]
    return UpgradesInfo(
        from_date=day_date(from_day),
        to_date=day_date(to_day),
        days=days,
        retrofits=[
            RetrofitInfo(
                code=option.code,
                name=option.name,
                measured_kwh_per_year=option.measured_kwh_per_year,
                saving_kwh_per_year=option.saving_kwh_per_year,
                saving_inr_per_year=option.saving_inr_per_year,
                cost_inr=option.cost_inr,
                payback_years=option.payback_years,
            )
            for option in options
        ],
        solar=SolarAssumptionsInfo(
            kwh_per_kwp_per_day=config.solar.kwh_per_kwp_per_day,
            cost_inr_per_kwp=config.solar.cost_inr_per_kwp,
        ),
        battery=BatteryAssumptionsInfo(
            cost_inr_per_kwh=config.battery.cost_inr_per_kwh,
            round_trip_efficiency=config.battery.round_trip_efficiency,
            max_c_rate=config.battery.max_c_rate,
        ),
    )


@router.get("/solar", response_model=SolarOptionInfo)
def solar_option(
    ctx: Context,
    kwp: Annotated[float, Query(ge=0, le=5000)],
    battery_kwh: Annotated[float, Query(ge=0, le=20000)],
    as_of: int | None = None,
) -> SolarOptionInfo:
    """Rooftop solar and a battery replayed against the last 28 days of the plant's load."""
    now = as_of if as_of is not None else SimClock(ctx.conn).now()
    from_day, to_day = _period(now, ctx.scenario.days)
    config = load_upgrade_config()
    slots = incomer_slots(ctx.conn, ctx.tariff, from_day, to_day, now)
    if not slots:
        raise ApiError(422, "There is no meter data for the main incomer yet.")
    result = simulate_solar(slots, kwp, battery_kwh, config)
    days = len(slots) / SLOTS_PER_DAY
    saving = per_year(result.cost_inr_before - result.cost_inr_after, days)
    investment = kwp * config.solar.cost_inr_per_kwp + battery_kwh * config.battery.cost_inr_per_kwh
    avoided_kwh = per_year(result.grid_kwh_before - result.grid_kwh_after, days)
    return SolarOptionInfo(
        from_date=day_date(from_day),
        to_date=day_date(to_day),
        kwp=kwp,
        battery_kwh=battery_kwh,
        grid_kwh_before=result.grid_kwh_before,
        grid_kwh_after=result.grid_kwh_after,
        cost_inr_before=result.cost_inr_before,
        cost_inr_after=result.cost_inr_after,
        solar_kwh=result.solar_kwh,
        solar_used_kwh=result.solar_used_kwh,
        battery_discharged_kwh=result.battery_discharged_kwh,
        peak_kwh_before=result.peak_kwh_before,
        peak_kwh_after=result.peak_kwh_after,
        max_kw_before=result.max_kw_before,
        max_kw_after=result.max_kw_after,
        saving_inr_per_year=saving,
        investment_inr=investment,
        payback_years=investment / saving if saving > 0 and investment > 0 else None,
        co2_t_per_year=avoided_kwh * ctx.plant.emission_kg_per_kwh / 1000,
    )


def _period(now: int, story_days: int) -> tuple[int, int]:
    """The last full days before `now`, at most PERIOD_DAYS of them."""
    to_day = min(day_index(now) - 1, story_days)
    if to_day < 1:
        raise ApiError(422, "Upgrade options need at least one full day of meter data.")
    return max(1, to_day - PERIOD_DAYS + 1), to_day
