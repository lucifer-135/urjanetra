"""Carbon ledger (PRD.md F18): Scope 2 from the plant's electricity, Scope 1 from diesel.

Scope 2 is the main incomer's kWh times the CEA grid factor in plant.yaml. Scope 1 is optional:
the diesel the generator burned, entered by hand, since the story has no generator. Both use the
same shift totals as the KPIs and verification, so a day's numbers agree across the dashboard.
"""

import datetime as dt
from dataclasses import dataclass

from sqlalchemy import Connection

from urjanetra.analytics.kpis import shift_kpis
from urjanetra.domain.config import PlantConfig
from urjanetra.domain.time import day_date

# IPCC 2006 default for diesel (gas oil): 74,100 kg CO2 per TJ at 0.0362 TJ per kL.
DIESEL_KG_PER_LITRE = 2.68
WEEK_DAYS = 7


@dataclass(frozen=True)
class CarbonSummary:
    period: str
    from_date: dt.date
    to_date: dt.date
    kwh: float
    liquid_t: float
    scope1_kg: float
    scope2_kg: float
    # Both scopes per tonne of liquid metal; None when nothing was melted.
    kg_per_t: float | None


@dataclass(frozen=True)
class CarbonDay:
    date: dt.date
    kwh: float
    liquid_t: float
    scope2_kg: float
    kg_per_t: float | None


@dataclass(frozen=True)
class CarbonWeek:
    week: int
    from_date: dt.date
    kg_per_t: float | None


def scope2_kg(kwh: float, plant: PlantConfig) -> float:
    return kwh * plant.emission_kg_per_kwh


def scope1_kg(diesel_litres: float) -> float:
    return diesel_litres * DIESEL_KG_PER_LITRE


def carbon_summary(
    conn: Connection,
    plant: PlantConfig,
    from_day: int,
    to_day: int,
    until_ts: int | None = None,
    diesel_litres: float = 0.0,
) -> CarbonSummary:
    """Emissions of days from_day to to_day, from the shifts that ended by `until_ts`."""
    days = carbon_days(conn, plant, from_day, to_day, until_ts)
    kwh = sum(day.kwh for day in days)
    liquid_t = sum(day.liquid_t for day in days)
    scope1, scope2 = scope1_kg(diesel_litres), scope2_kg(kwh, plant)
    first, last = day_date(from_day), day_date(to_day)
    return CarbonSummary(
        period=f"{first.isoformat()} to {last.isoformat()}",
        from_date=first,
        to_date=last,
        kwh=kwh,
        liquid_t=liquid_t,
        scope1_kg=scope1,
        scope2_kg=scope2,
        kg_per_t=_per_tonne(scope1 + scope2, liquid_t),
    )


def carbon_days(
    conn: Connection, plant: PlantConfig, from_day: int, to_day: int, until_ts: int | None = None
) -> list[CarbonDay]:
    """One row per production date with a finished shift, in date order."""
    frame = shift_kpis(conn, plant, from_day, to_day, until_ts)
    totals = frame.groupby("date")[["kwh_total", "liquid_t"]].sum()
    return [
        CarbonDay(
            date=date,
            kwh=float(kwh),
            liquid_t=float(tonnes),
            scope2_kg=scope2_kg(float(kwh), plant),
            kg_per_t=_per_tonne(scope2_kg(float(kwh), plant), float(tonnes)),
        )
        for date, kwh, tonnes in zip(
            totals.index, totals["kwh_total"], totals["liquid_t"], strict=True
        )
    ]


def weekly_intensity(
    conn: Connection, plant: PlantConfig, to_day: int, until_ts: int | None = None
) -> list[CarbonWeek]:
    """Scope 2 kg CO2 per tonne of liquid metal for each story week up to `to_day`."""
    story_start = day_date(1)
    kwh: dict[int, float] = {}
    tonnes: dict[int, float] = {}
    for day in carbon_days(conn, plant, 1, to_day, until_ts):
        week = (day.date - story_start).days // WEEK_DAYS + 1
        kwh[week] = kwh.get(week, 0.0) + day.kwh
        tonnes[week] = tonnes.get(week, 0.0) + day.liquid_t
    return [
        CarbonWeek(
            week=week,
            from_date=day_date((week - 1) * WEEK_DAYS + 1),
            kg_per_t=_per_tonne(scope2_kg(kwh[week], plant), tonnes[week]),
        )
        for week in sorted(kwh)
    ]


def _per_tonne(kg: float, tonnes: float) -> float | None:
    return kg / tonnes if tonnes > 0 else None
