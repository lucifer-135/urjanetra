"""Upgrade options (PRD.md F24): equipment retrofits, and rooftop solar with a battery.

Both start from what the meters measured, so the figures follow this plant's own loads. A
retrofit saves a share of its load group's energy at the price that energy was bought for. The
solar what-if replays the plant's 15-minute load against an average sunny day: solar power
serves the load first, any surplus charges the battery, the battery also charges from the grid
in cheap solar hours, and it discharges in peak hours. Nothing is exported, because export rules
differ by state. Prices and saving shares are team assumptions (config/upgrades.yaml).
"""

import math
from dataclasses import dataclass

from sqlalchemy import Connection, select

from urjanetra.analytics.kpis import shift_kpis
from urjanetra.domain.config import (
    PlantConfig,
    RetrofitSpec,
    SolarSpec,
    TariffConfig,
    UpgradeConfig,
)
from urjanetra.domain.tariff import TariffSlot, price_inr_per_kwh
from urjanetra.domain.time import day_date, day_start_ts, minute_of_day
from urjanetra.store.tables import channel, interval_15min, shift_energy

SLOT_HOURS = 0.25
SLOT_MINUTES = 15
DAYS_PER_YEAR = 365
SUNRISE_MIN = 6 * 60
SUNSET_MIN = 18 * 60


@dataclass(frozen=True)
class RetrofitOption:
    code: str
    name: str
    measured_kwh_per_year: float
    saving_kwh_per_year: float
    saving_inr_per_year: float
    cost_inr: float
    # None when the group used no energy in the period, so nothing would be saved.
    payback_years: float | None


@dataclass(frozen=True)
class SolarSlot:
    minute: int
    load_kw: float
    kind: str
    price_inr_per_kwh: float


@dataclass(frozen=True)
class SolarResult:
    grid_kwh_before: float
    grid_kwh_after: float
    cost_inr_before: float
    cost_inr_after: float
    solar_kwh: float
    # Solar energy used by the plant, directly or after the battery stored it.
    solar_used_kwh: float
    battery_discharged_kwh: float
    peak_kwh_before: float
    peak_kwh_after: float
    max_kw_before: float
    max_kw_after: float


def retrofit_option(
    spec: RetrofitSpec, kwh: float, energy_cost_inr: float, days: int
) -> RetrofitOption:
    """The yearly saving of a retrofit, from its group's energy and cost over `days` days."""
    per_year = DAYS_PER_YEAR / days
    saving_kwh = spec.saving_share * kwh * per_year
    price = energy_cost_inr / kwh if kwh > 0 else 0.0
    saving_inr = saving_kwh * price
    return RetrofitOption(
        code=spec.code,
        name=spec.name,
        measured_kwh_per_year=kwh * per_year,
        saving_kwh_per_year=saving_kwh,
        saving_inr_per_year=saving_inr,
        cost_inr=spec.cost_inr,
        payback_years=spec.cost_inr / saving_inr if saving_inr > 0 else None,
    )


def solar_kw_per_kwp(minute: int, solar: SolarSpec) -> float:
    """Average output of one kWp in the 15-minute slot starting at `minute`.

    A sine from sunrise to sunset, taken at the slot's middle and scaled so that a whole day
    gives the configured energy.
    """
    middle = minute + SLOT_MINUTES / 2
    if not SUNRISE_MIN <= middle < SUNSET_MIN:
        return 0.0
    daylight_h = (SUNSET_MIN - SUNRISE_MIN) / 60
    peak_kw = solar.kwh_per_kwp_per_day * math.pi / (2 * daylight_h)
    return peak_kw * math.sin(math.pi * (middle - SUNRISE_MIN) / (SUNSET_MIN - SUNRISE_MIN))


def simulate_solar(
    slots: list[SolarSlot], kwp: float, battery_kwh: float, config: UpgradeConfig
) -> SolarResult:
    """The plant's grid energy and bill over `slots`, before and after solar and a battery."""
    one_way = math.sqrt(config.battery.round_trip_efficiency)
    power_kwh = battery_kwh * config.battery.max_c_rate * SLOT_HOURS
    stored = 0.0
    totals = dict.fromkeys(
        ("grid", "cost", "solar", "solar_used", "discharged", "peak", "max_kw"), 0.0
    )
    before = dict.fromkeys(("grid", "cost", "peak", "max_kw"), 0.0)
    for slot in slots:
        load = slot.load_kw * SLOT_HOURS
        solar = kwp * solar_kw_per_kwp(slot.minute, config.solar) * SLOT_HOURS
        direct = min(solar, load)
        need = load - direct
        from_solar = min(solar - direct, power_kwh, (battery_kwh - stored) / one_way)
        stored += from_solar * one_way
        from_grid = 0.0
        if slot.kind == "solar":
            from_grid = min(power_kwh - from_solar, (battery_kwh - stored) / one_way)
            stored += from_grid * one_way
        discharged = 0.0
        if slot.kind == "peak":
            discharged = min(need, power_kwh, stored * one_way)
            stored -= discharged / one_way
        grid = need + from_grid - discharged

        totals["grid"] += grid
        totals["cost"] += grid * slot.price_inr_per_kwh
        totals["solar"] += solar
        totals["solar_used"] += direct + from_solar
        totals["discharged"] += discharged
        totals["max_kw"] = max(totals["max_kw"], grid / SLOT_HOURS)
        before["grid"] += load
        before["cost"] += load * slot.price_inr_per_kwh
        before["max_kw"] = max(before["max_kw"], slot.load_kw)
        if slot.kind == "peak":
            totals["peak"] += grid
            before["peak"] += load
    return SolarResult(
        grid_kwh_before=before["grid"],
        grid_kwh_after=totals["grid"],
        cost_inr_before=before["cost"],
        cost_inr_after=totals["cost"],
        solar_kwh=totals["solar"],
        solar_used_kwh=totals["solar_used"],
        battery_discharged_kwh=totals["discharged"],
        peak_kwh_before=before["peak"],
        peak_kwh_after=totals["peak"],
        max_kw_before=before["max_kw"],
        max_kw_after=totals["max_kw"],
    )


def group_energy(
    conn: Connection, plant: PlantConfig, from_day: int, to_day: int, until_ts: int
) -> dict[str, tuple[float, float]]:
    """kWh and rupees of each load group over the shifts of the days that ended by `until_ts`."""
    frame = shift_kpis(conn, plant, from_day, to_day, until_ts)
    finished = {
        (date.isoformat(), shift) for date, shift in zip(frame["date"], frame["shift"], strict=True)
    }
    totals: dict[str, tuple[float, float]] = {}
    rows = conn.execute(
        select(
            shift_energy.c.date,
            shift_energy.c.shift,
            shift_energy.c.group_code,
            shift_energy.c.kwh,
            shift_energy.c.cost_inr,
        ).where(
            shift_energy.c.date.between(
                day_date(from_day).isoformat(), day_date(to_day).isoformat()
            )
        )
    )
    for row in rows:
        if (row.date, row.shift) in finished:
            kwh, cost = totals.get(row.group_code, (0.0, 0.0))
            totals[row.group_code] = (kwh + row.kwh, cost + row.cost_inr)
    return totals


def incomer_slots(
    conn: Connection, tariff: TariffConfig, from_day: int, to_day: int, until_ts: int
) -> list[SolarSlot]:
    """The main incomer's 15-minute load over the days, up to `until_ts`, with its prices."""
    incomer = conn.execute(select(channel.c.id).where(channel.c.code == "INC")).scalar_one()
    rows = conn.execute(
        select(interval_15min.c.ts_start, interval_15min.c.kw_avg, interval_15min.c.tariff_slot)
        .where(
            interval_15min.c.channel_id == incomer,
            interval_15min.c.ts_start >= day_start_ts(from_day),
            interval_15min.c.ts_start < day_start_ts(to_day + 1),
            interval_15min.c.ts_start + SLOT_MINUTES * 60 <= until_ts,
        )
        .order_by(interval_15min.c.ts_start)
    )
    return [
        SolarSlot(
            minute=minute_of_day(ts),
            load_kw=kw,
            kind=slot,
            price_inr_per_kwh=price_inr_per_kwh(TariffSlot(slot), tariff),
        )
        for ts, kw, slot in rows
    ]


def per_year(value: float, days: float) -> float:
    return value * DAYS_PER_YEAR / days
