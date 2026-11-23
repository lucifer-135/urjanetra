"""Carbon ledger (PRD.md F18): Scope 2 from the plant's electricity, Scope 1 from diesel.

Scope 2 is the main incomer's kWh times the CEA grid factor in plant.yaml. Scope 1 is optional:
the diesel the generator burned, entered by hand, since the story has no generator. Both use the
same shift totals as the KPIs and verification, so a day's numbers agree across the dashboard.

Buyers ask for the carbon in a tonne of their product, so the period's emissions are also split
by heat and by alloy. Each heat carries the furnace energy it drew. The rest of the plant's
energy (compressors, sand plant, pumps, lights, idle furnaces) and any diesel are shared by
tonnes of liquid metal, and good castings are assumed to come out of each alloy's metal at the
same rate, because the plant counts rejects per shift, not per alloy.
"""

import datetime as dt
from dataclasses import dataclass

from sqlalchemy import Connection, select

from urjanetra.analytics.kpis import shift_kpis
from urjanetra.domain.config import Alloy, PlantConfig
from urjanetra.domain.time import ShiftKey, day_date, day_start_ts, shift_bounds, shift_of
from urjanetra.store.tables import heat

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
    good_t: float
    scope1_kg: float
    scope2_kg: float
    # Both scopes per tonne of liquid metal; None when nothing was melted.
    kg_per_t: float | None


@dataclass(frozen=True)
class MeltedHeat:
    heat_id: str
    # The production date of the shift in which the heat started.
    date: dt.date
    furnace: str
    alloy: Alloy
    liquid_t: float
    kwh: float


@dataclass(frozen=True)
class HeatCarbon:
    heat_id: str
    date: dt.date
    furnace: str
    alloy: Alloy
    liquid_t: float
    good_t: float
    melting_kwh: float
    shared_kwh: float
    scope2_kg: float


@dataclass(frozen=True)
class ProductCarbon:
    alloy: Alloy
    heats: int
    liquid_t: float
    good_t: float
    melting_kwh: float
    shared_kwh: float
    scope1_kg: float
    scope2_kg: float
    # Per tonne of good castings; None when no good castings were made.
    kg_per_good_t: float | None
    kwh_per_good_t: float | None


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
    frame = shift_kpis(conn, plant, from_day, to_day, until_ts)
    kwh = float(frame["kwh_total"].sum())
    liquid_t = float(frame["liquid_t"].sum())
    scope1, scope2 = scope1_kg(diesel_litres), scope2_kg(kwh, plant)
    first, last = day_date(from_day), day_date(to_day)
    return CarbonSummary(
        period=f"{first.isoformat()} to {last.isoformat()}",
        from_date=first,
        to_date=last,
        kwh=kwh,
        liquid_t=liquid_t,
        good_t=float(frame["good_t"].sum()),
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


def heat_carbon(
    conn: Connection, plant: PlantConfig, from_day: int, to_day: int, until_ts: int | None = None
) -> list[HeatCarbon]:
    """The period's electricity and good castings, split over the heats it melted.

    The period is the shifts that ended by `until_ts`, as in `carbon_summary`, and a heat
    belongs to the shift in which it started, so the heats' energy adds up to the period's.
    """
    frame = shift_kpis(conn, plant, from_day, to_day, until_ts)
    shifts = set(zip(frame["date"], frame["shift"], strict=True))
    last_shift_end = shift_bounds(ShiftKey(day_date(to_day), "C"))[1]
    query = (
        select(heat)
        .where(heat.c.start_ts >= day_start_ts(from_day), heat.c.start_ts < last_shift_end)
        .order_by(heat.c.start_ts)
    )
    if until_ts is not None:
        query = query.where(heat.c.tap_ts <= until_ts)
    melted = [
        MeltedHeat(
            heat_id=row["id"],
            date=shift_of(row["start_ts"]).date,
            furnace=row["furnace_code"],
            alloy=row["alloy"],
            liquid_t=row["liquid_t"],
            kwh=row["kwh"],
        )
        for row in conn.execute(query).mappings()
        if tuple(shift_of(row["start_ts"])) in shifts
    ]
    return allocate_to_heats(
        melted, float(frame["kwh_total"].sum()), float(frame["good_t"].sum()), plant
    )


def allocate_to_heats(
    heats: list[MeltedHeat], period_kwh: float, good_t: float, plant: PlantConfig
) -> list[HeatCarbon]:
    """Each heat's own furnace energy plus its share, by liquid metal, of the rest."""
    liquid_t = sum(melted.liquid_t for melted in heats)
    if liquid_t <= 0:
        return []
    shared_kwh = period_kwh - sum(melted.kwh for melted in heats)
    rows = []
    for melted in heats:
        share = melted.liquid_t / liquid_t
        heat_shared_kwh = shared_kwh * share
        rows.append(
            HeatCarbon(
                heat_id=melted.heat_id,
                date=melted.date,
                furnace=melted.furnace,
                alloy=melted.alloy,
                liquid_t=melted.liquid_t,
                good_t=good_t * share,
                melting_kwh=melted.kwh,
                shared_kwh=heat_shared_kwh,
                scope2_kg=scope2_kg(melted.kwh + heat_shared_kwh, plant),
            )
        )
    return rows


def product_carbon(heats: list[HeatCarbon], diesel_litres: float) -> list[ProductCarbon]:
    """One row per alloy, in name order; the diesel is shared by liquid metal."""
    liquid_t = sum(row.liquid_t for row in heats)
    diesel_kg = scope1_kg(diesel_litres)
    products = []
    for alloy in sorted({row.alloy for row in heats}):
        rows = [row for row in heats if row.alloy == alloy]
        alloy_liquid_t = sum(row.liquid_t for row in rows)
        good_t = sum(row.good_t for row in rows)
        melting_kwh = sum(row.melting_kwh for row in rows)
        shared_kwh = sum(row.shared_kwh for row in rows)
        scope1 = diesel_kg * alloy_liquid_t / liquid_t
        scope2 = sum(row.scope2_kg for row in rows)
        products.append(
            ProductCarbon(
                alloy=alloy,
                heats=len(rows),
                liquid_t=alloy_liquid_t,
                good_t=good_t,
                melting_kwh=melting_kwh,
                shared_kwh=shared_kwh,
                scope1_kg=scope1,
                scope2_kg=scope2,
                kg_per_good_t=_per_tonne(scope1 + scope2, good_t),
                kwh_per_good_t=_per_tonne(melting_kwh + shared_kwh, good_t),
            )
        )
    return products


def _per_tonne(kg: float, tonnes: float) -> float | None:
    return kg / tonnes if tonnes > 0 else None
