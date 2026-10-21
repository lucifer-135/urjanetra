import pytest
from sqlalchemy import Connection, func, select

from urjanetra.domain.batch import IngestBatch, PowerReading
from urjanetra.domain.config import load_plant_config, load_tariff_config
from urjanetra.domain.time import day_start_ts
from urjanetra.ingest.service import ingest
from urjanetra.sim.effects import behaviour_for
from urjanetra.sim.engine import PlantSimulator
from urjanetra.sim.scenario import load_scenario
from urjanetra.store.tables import channel, heat, reading_1min, shift_production

SEED = 42
METERED_LOADS = ("F1", "F2", "AIR", "SAND", "FETT", "PUMP")


def simulated_batch(start_ts: int, end_ts: int) -> IngestBatch:
    plant = load_plant_config()
    sim = PlantSimulator(plant, load_tariff_config(), load_scenario("demo"), SEED)
    return sim.simulate_window(start_ts, end_ts, behaviour_for({}, [], plant, start_ts)).batch


def minute_readings(conn: Connection, code: str) -> dict[int, float]:
    rows = conn.execute(
        select(reading_1min.c.ts, reading_1min.c.kw)
        .join(channel, channel.c.id == reading_1min.c.channel_id)
        .where(channel.c.code == code)
    )
    return {ts: kw for ts, kw in rows}


def reading_count(conn: Connection) -> int:
    return conn.execute(select(func.count()).select_from(reading_1min)).scalar_one()


def test_ingest_idempotent(conn: Connection) -> None:
    start = day_start_ts(10) + 8 * 3600
    batch = simulated_batch(start, start + 3600)

    first = ingest(conn, batch)
    rows_after_first = reading_count(conn)
    second = ingest(conn, batch)

    assert first.inserted == len(batch.readings)
    assert second.inserted == 0
    assert second.duplicates == len(batch.readings)
    assert reading_count(conn) == rows_after_first


def test_rejects_bad_reading(conn: Connection) -> None:
    ts = day_start_ts(10)
    batch = IngestBatch(readings=(PowerReading("F1", ts, 10.0), PowerReading("AIR", ts, -1.0)))

    with pytest.raises(ValueError, match="AIR"):
        ingest(conn, batch)
    assert reading_count(conn) == 0


@pytest.mark.parametrize(
    ("reading", "message"),
    [
        (PowerReading("XYZ", 1_767_551_400, 1.0), "XYZ"),
        (PowerReading("MISC", 1_767_551_400, 1.0), "MISC"),
        (PowerReading("AIR", 1_767_551_430, 1.0), "minute"),
    ],
)
def test_rejects_unknown_derived_or_unaligned(
    conn: Connection, reading: PowerReading, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        ingest(conn, IngestBatch(readings=(reading,)))


def test_misc_derived(conn: Connection) -> None:
    start = day_start_ts(10) + 8 * 3600
    ingest(conn, simulated_batch(start, start + 3600))

    incomer = minute_readings(conn, "INC")
    loads = {code: minute_readings(conn, code) for code in METERED_LOADS}
    misc = minute_readings(conn, "MISC")

    assert set(misc) == set(incomer)
    for ts, misc_kw in misc.items():
        expected = incomer[ts] - sum(loads[code][ts] for code in METERED_LOADS)
        assert misc_kw == pytest.approx(expected, abs=1e-6)


def test_heats_and_shift_production_stored(conn: Connection) -> None:
    batch = simulated_batch(day_start_ts(10), day_start_ts(11))

    ingest(conn, batch)
    ingest(conn, batch)

    heat_rows = conn.execute(select(func.count()).select_from(heat)).scalar_one()
    production_rows = conn.execute(select(func.count()).select_from(shift_production)).scalar_one()
    assert heat_rows == len(batch.heats)
    assert production_rows == 3
