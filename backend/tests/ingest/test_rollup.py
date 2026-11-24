from datetime import date

import pytest
from sqlalchemy import Connection, select

from urjanetra.domain.batch import IngestBatch, PowerReading
from urjanetra.domain.config import load_plant_config, load_tariff_config
from urjanetra.domain.time import ShiftKey, day_start_ts
from urjanetra.ingest.rollup import rollup_15min, rollup_shift
from urjanetra.ingest.service import ingest
from urjanetra.sim.effects import behaviour_for
from urjanetra.sim.engine import PlantSimulator
from urjanetra.sim.scenario import load_scenario
from urjanetra.store.tables import channel, interval_15min, reading_1min, shift_energy

SEED = 42
# One complete minute: the six metered loads add up to 92 kW, so MISC is 8 kW.
MINUTE_KW = {
    "INC": 100.0,
    "F1": 50.0,
    "F2": 20.0,
    "AIR": 10.0,
    "SAND": 5.0,
    "FETT": 4.0,
    "PUMP": 3.0,
}


def complete_minutes(first_ts: int, minutes: int) -> IngestBatch:
    return IngestBatch(
        readings=tuple(
            PowerReading(code, first_ts + m * 60, kw)
            for m in range(minutes)
            for code, kw in MINUTE_KW.items()
        )
    )


def interval_slots(conn: Connection, code: str) -> dict[int, str]:
    rows = conn.execute(
        select(interval_15min.c.ts_start, interval_15min.c.tariff_slot)
        .join(channel, channel.c.id == interval_15min.c.channel_id)
        .where(channel.c.code == code)
    )
    return {ts: slot for ts, slot in rows}


def test_rollup_matches_minutes(conn: Connection) -> None:
    plant = load_plant_config()
    sim = PlantSimulator(plant, load_tariff_config(), load_scenario("demo"), SEED)
    start, end = day_start_ts(10), day_start_ts(11)
    ingest(conn, sim.simulate_window(start, end, behaviour_for({}, [], plant, start)).batch)

    rollup_15min(conn, load_tariff_config(), start, end)

    minute_kwh = conn.execute(select(reading_1min.c.kw)).scalars().all()
    interval_kwh = conn.execute(select(interval_15min.c.kwh)).scalars().all()
    assert sum(interval_kwh) == pytest.approx(sum(minute_kwh) / 60, rel=0.001)
    assert len(interval_kwh) == 8 * 96


def test_tariff_slot_tag(conn: Connection) -> None:
    start = day_start_ts(10) + (8 * 60 + 45) * 60
    ingest(conn, complete_minutes(start, 30))

    rollup_15min(conn, load_tariff_config(), start, start + 30 * 60)

    slots = interval_slots(conn, "AIR")
    assert slots == {start: "peak", start + 15 * 60: "solar"}


def test_reactive_power_is_stored_and_averaged(conn: Connection) -> None:
    start = day_start_ts(10) + 12 * 3600
    readings = [
        PowerReading(code, start + m * 60, kw, kvar=kw * 0.5 + m)
        for m in range(15)
        for code, kw in MINUTE_KW.items()
    ]
    ingest(conn, IngestBatch(readings=tuple(readings)))

    rollup_15min(conn, load_tariff_config(), start, start + 15 * 60)

    rows = {
        code: kvar_avg
        for code, kvar_avg in conn.execute(
            select(channel.c.code, interval_15min.c.kvar_avg).join(
                channel, channel.c.id == interval_15min.c.channel_id
            )
        )
    }
    # Minutes 0-14 add 0 to 14 kVAr, 7 on average.
    assert rows["INC"] == pytest.approx(50.0 + 7.0)
    # MISC is derived from active power only, so it has no reactive power.
    assert rows["MISC"] is None


def test_readings_without_reactive_power_still_roll_up(conn: Connection) -> None:
    start = day_start_ts(10) + 12 * 3600
    ingest(conn, complete_minutes(start, 15))

    rollup_15min(conn, load_tariff_config(), start, start + 15 * 60)

    assert set(conn.execute(select(interval_15min.c.kvar_avg)).scalars()) == {None}


def test_rollup_needs_quarter_hour_bounds(conn: Connection) -> None:
    with pytest.raises(ValueError, match="15-minute"):
        rollup_15min(conn, load_tariff_config(), day_start_ts(10) + 60, day_start_ts(10) + 3600)


def test_shift_c_attribution(conn: Connection) -> None:
    late_evening = day_start_ts(10) + 23 * 3600
    early_morning = day_start_ts(11) + 3 * 3600
    ingest(conn, complete_minutes(late_evening, 15))
    ingest(conn, complete_minutes(early_morning, 15))
    tariff = load_tariff_config()
    rollup_15min(conn, tariff, late_evening, late_evening + 900)
    rollup_15min(conn, tariff, early_morning, early_morning + 900)

    day10_c = ShiftKey(date(2026, 1, 14), "C")
    rollup_shift(conn, tariff, day10_c)
    rollup_shift(conn, tariff, ShiftKey(date(2026, 1, 15), "A"))

    rows = {
        (row.date, row.shift, row.group_code): row
        for row in conn.execute(select(shift_energy)).mappings()
    }
    air = rows[("2026-01-14", "C", "air")]
    assert air["kwh"] == pytest.approx(2 * 15 * 10.0 / 60)
    assert air["normal_kwh"] == pytest.approx(air["kwh"])
    assert air["cost_inr"] == pytest.approx(air["kwh"] * 7.50)
    assert ("2026-01-15", "A", "air") not in rows
