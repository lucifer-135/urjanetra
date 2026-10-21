"""Energy and production KPIs for each shift and for any period (ARCHITECTURE.md section 6.5).

SEC is energy per tonne of liquid metal (DECISIONS.md D03). Plant energy is the main incomer,
which includes the derived lighting and misc load.
"""

import datetime as dt
from dataclasses import dataclass
from typing import NamedTuple, get_args

import pandas as pd
from sqlalchemy import Connection, func, select

from urjanetra.domain.config import PlantConfig, ShiftName, TariffConfig
from urjanetra.domain.tariff import TariffSlot, price_inr_per_kwh
from urjanetra.domain.time import (
    SIM_DAY_1,
    ShiftKey,
    day_index,
    is_working_day,
    shift_bounds,
    shift_of,
    to_plant_time,
)
from urjanetra.ingest.rollup import INTERVAL_SECONDS
from urjanetra.store.tables import channel, heat, interval_15min, shift_energy, shift_production

PLANT_GROUP = "incomer"
LOAD_GROUPS = ("furnace", "air", "sand_fettling", "pumps", "lighting_misc")
HOUR_SECONDS = 3600

SHIFT_KPI_COLUMNS = [
    "date",
    "shift",
    "working",
    "liquid_t",
    "melt_t",
    "moulding_t",
    "sg_share",
    "ambient_c",
    "good_t",
    "kwh_total",
    *(f"kwh_{group}" for group in LOAD_GROUPS),
    "cost_inr",
    "kg_co2",
    "sec_plant",
    "sec_furnace",
    "energy_per_good_t",
    "reject_rate",
    "peak_share",
]


@dataclass(frozen=True)
class KpiSummary:
    from_ts: int
    to_ts: int
    liquid_t: float
    kwh_total: float
    sec_plant: float | None
    sec_furnace: float | None
    energy_per_good_t: float | None
    cost_inr: float
    kg_co2: float
    reject_rate: float | None
    peak_share: float | None


def sec(kwh: float, tonnes: float) -> float | None:
    """Specific energy consumption in kWh per tonne; None when nothing was produced."""
    return _ratio(kwh, tonnes)


def shift_kpis(
    conn: Connection,
    plant: PlantConfig,
    from_day: int,
    to_day: int,
    until_ts: int | None = None,
) -> pd.DataFrame:
    """One row per recorded shift of days from_day to to_day, in SHIFT_KPI_COLUMNS order.

    Values that do not exist, such as SEC in a shift without production, are NaN. With
    `until_ts`, only shifts that ended by then are included, so Story mode never shows the future.
    """
    first, last = _day_date(from_day), _day_date(to_day)
    shifts = [
        record
        for record in _load_shifts(conn, first, last)
        if until_ts is None or record.end_ts <= until_ts
    ]
    melt_t = _melt_tonnes(
        conn, shift_bounds(ShiftKey(first, "A"))[0], shift_bounds(ShiftKey(last, "C"))[1], until_ts
    )
    # Moulding, knockout and fettling run through each working day whatever hour the heats tap,
    # so a day's tonnes are spread over its shifts by their working hours (a full working day
    # gives a third to each shift). Until the day's last shift ends, this uses the shifts so far.
    day_tonnes: dict[dt.date, float] = {}
    for record in shifts:
        day_tonnes[record.key.date] = day_tonnes.get(record.key.date, 0.0) + record.liquid_t

    rows = []
    for record in shifts:
        working = _working_share(record.key)
        day_working = sum(_working_share(ShiftKey(record.key.date, s)) for s in get_args(ShiftName))
        plant_energy, furnace = record.group(PLANT_GROUP), record.group("furnace")
        rows.append(
            {
                "date": record.key.date,
                "shift": record.key.shift,
                "working": working,
                "liquid_t": record.liquid_t,
                "melt_t": melt_t.get(record.key, 0.0),
                "moulding_t": day_tonnes[record.key.date] * working / day_working
                if day_working > 0
                else 0.0,
                "sg_share": record.sg_share,
                "ambient_c": record.ambient_c,
                "good_t": record.good_t,
                "kwh_total": plant_energy.kwh,
                **{f"kwh_{group}": record.group(group).kwh for group in LOAD_GROUPS},
                "cost_inr": plant_energy.cost_inr,
                "kg_co2": plant_energy.kwh * plant.emission_kg_per_kwh,
                "sec_plant": sec(plant_energy.kwh, record.liquid_t),
                "sec_furnace": sec(furnace.kwh, record.liquid_t),
                "energy_per_good_t": sec(plant_energy.kwh, record.good_t),
                "reject_rate": _ratio(record.rejected_t, record.good_t + record.rejected_t),
                "peak_share": _ratio(furnace.peak_kwh, furnace.kwh),
            }
        )
    frame = pd.DataFrame(rows, columns=SHIFT_KPI_COLUMNS)
    return frame.astype({column: float for column in SHIFT_KPI_COLUMNS[2:]})


def period_summary(
    conn: Connection, plant: PlantConfig, tariff: TariffConfig, from_ts: int, to_ts: int
) -> KpiSummary:
    """KPIs for [from_ts, to_ts), which may end in the middle of a shift.

    Energy, cost and peak share use the 15-minute intervals that ended by `to_ts`, and tonnes
    use the heats tapped in the period. Castings are counted when a shift ends, so the rejection
    rate and energy per good tonne use only the shifts that ran entirely inside the period.
    """
    kwh_by_slot = _interval_kwh_by_slot(conn, from_ts, to_ts)
    plant_kwh, furnace_kwh = kwh_by_slot.get(PLANT_GROUP, {}), kwh_by_slot.get("furnace", {})
    kwh_total, kwh_furnace = sum(plant_kwh.values()), sum(furnace_kwh.values())
    liquid_t = conn.execute(
        select(func.coalesce(func.sum(heat.c.liquid_t), 0.0)).where(
            heat.c.tap_ts >= from_ts, heat.c.tap_ts < to_ts
        )
    ).scalar_one()

    finished = [
        record
        for record in _load_shifts(conn, _plant_date(from_ts), _plant_date(to_ts))
        if from_ts <= record.start_ts and record.end_ts <= to_ts
    ]
    good_t = sum(record.good_t for record in finished)
    rejected_t = sum(record.rejected_t for record in finished)
    finished_kwh = sum(record.group(PLANT_GROUP).kwh for record in finished)

    return KpiSummary(
        from_ts=from_ts,
        to_ts=to_ts,
        liquid_t=liquid_t,
        kwh_total=kwh_total,
        sec_plant=sec(kwh_total, liquid_t),
        sec_furnace=sec(kwh_furnace, liquid_t),
        energy_per_good_t=sec(finished_kwh, good_t),
        cost_inr=sum(kwh * price_inr_per_kwh(slot, tariff) for slot, kwh in plant_kwh.items()),
        kg_co2=kwh_total * plant.emission_kg_per_kwh,
        reject_rate=_ratio(rejected_t, good_t + rejected_t),
        peak_share=_ratio(furnace_kwh.get(TariffSlot.PEAK, 0.0), kwh_furnace),
    )


class _GroupEnergy(NamedTuple):
    kwh: float
    peak_kwh: float
    cost_inr: float


_NO_ENERGY = _GroupEnergy(0.0, 0.0, 0.0)


@dataclass(frozen=True)
class _ShiftRecord:
    key: ShiftKey
    liquid_t: float
    good_t: float
    rejected_t: float
    sg_share: float
    ambient_c: float
    energy: dict[str, _GroupEnergy]

    @property
    def start_ts(self) -> int:
        return shift_bounds(self.key)[0]

    @property
    def end_ts(self) -> int:
        return shift_bounds(self.key)[1]

    def group(self, group_code: str) -> _GroupEnergy:
        return self.energy.get(group_code, _NO_ENERGY)


def _load_shifts(conn: Connection, first: dt.date, last: dt.date) -> list[_ShiftRecord]:
    """Recorded shifts dated first to last, with their energy by load group."""
    dates = (first.isoformat(), last.isoformat())
    energy: dict[tuple[str, str], dict[str, _GroupEnergy]] = {}
    for row in conn.execute(
        select(
            shift_energy.c.date,
            shift_energy.c.shift,
            shift_energy.c.group_code,
            shift_energy.c.kwh,
            shift_energy.c.peak_kwh,
            shift_energy.c.cost_inr,
        ).where(shift_energy.c.date.between(*dates))
    ):
        energy.setdefault((row.date, row.shift), {})[row.group_code] = _GroupEnergy(
            row.kwh, row.peak_kwh, row.cost_inr
        )
    production = conn.execute(
        select(shift_production)
        .where(shift_production.c.date.between(*dates))
        .order_by(shift_production.c.date, shift_production.c.shift)
    ).mappings()
    return [
        _ShiftRecord(
            key=ShiftKey(dt.date.fromisoformat(row["date"]), row["shift"]),
            liquid_t=row["liquid_t"],
            good_t=row["good_castings_t"],
            rejected_t=row["rejected_t"],
            sg_share=row["sg_share"],
            ambient_c=row["ambient_c"],
            energy=energy.get((row["date"], row["shift"]), {}),
        )
        for row in production
    ]


def _interval_kwh_by_slot(
    conn: Connection, from_ts: int, to_ts: int
) -> dict[str, dict[TariffSlot, float]]:
    """Plant and furnace kWh by tariff slot, from the 15-minute intervals inside the period."""
    rows = conn.execute(
        select(channel.c.group_code, interval_15min.c.tariff_slot, func.sum(interval_15min.c.kwh))
        .join(channel, channel.c.id == interval_15min.c.channel_id)
        .where(
            channel.c.group_code.in_((PLANT_GROUP, "furnace")),
            interval_15min.c.ts_start >= from_ts,
            interval_15min.c.ts_start <= to_ts - INTERVAL_SECONDS,
        )
        .group_by(channel.c.group_code, interval_15min.c.tariff_slot)
    )
    kwh_by_group: dict[str, dict[TariffSlot, float]] = {}
    for group_code, slot, kwh in rows:
        kwh_by_group.setdefault(group_code, {})[TariffSlot(slot)] = kwh
    return kwh_by_group


def _melt_tonnes(
    conn: Connection, start_ts: int, end_ts: int, until_ts: int | None
) -> dict[ShiftKey, float]:
    """Each heat's tonnes split over the shifts by its time in the furnace, from charge to tap.

    Furnace energy is used while a heat melts, often in the shift before the one it taps in,
    so these tonnes match each shift's furnace energy better than the tonnes tapped in it.
    """
    query = select(heat.c.start_ts, heat.c.tap_ts, heat.c.liquid_t).where(
        heat.c.tap_ts > start_ts, heat.c.start_ts < end_ts
    )
    if until_ts is not None:
        # A heat's tonnes are known once it is tapped.
        query = query.where(heat.c.tap_ts < until_ts)
    tonnes: dict[ShiftKey, float] = {}
    for heat_start, tap_ts, liquid_t in conn.execute(query):
        ts = heat_start
        while ts < tap_ts:
            key = shift_of(ts)
            part_end = min(shift_bounds(key)[1], tap_ts)
            tonnes[key] = tonnes.get(key, 0.0) + liquid_t * (part_end - ts) / (tap_ts - heat_start)
            ts = part_end
    return tonnes


def _working_share(key: ShiftKey) -> float:
    """Share of the shift's hours that fall on working days; only shift C crosses midnight."""
    start, end = shift_bounds(key)
    hours = range(start, end, HOUR_SECONDS)
    return sum(is_working_day(day_index(ts)) for ts in hours) / len(hours)


def _ratio(numerator: float, denominator: float) -> float | None:
    return numerator / denominator if denominator > 0 else None


def _day_date(day: int) -> dt.date:
    return SIM_DAY_1 + dt.timedelta(days=day - 1)


def _plant_date(ts: int) -> dt.date:
    return to_plant_time(ts).date()
