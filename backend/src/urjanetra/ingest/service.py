"""Ingestion: validate a batch from the plant and store each record exactly once.

Batches can arrive twice (for example after an edge gateway reconnects), so every insert
ignores rows that already exist.
"""

import math
from dataclasses import dataclass

from sqlalchemy import Connection, func, literal, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from urjanetra.domain.batch import IngestBatch
from urjanetra.store.tables import channel, heat, motor_reading, reading_1min, shift_production


@dataclass(frozen=True)
class IngestResult:
    inserted: int
    duplicates: int


@dataclass(frozen=True)
class _Channels:
    ids: dict[str, int]
    derived_codes: frozenset[str]
    incomer_id: int
    derived_id: int
    load_ids: tuple[int, ...]

    @classmethod
    def load(cls, conn: Connection) -> "_Channels":
        rows = conn.execute(
            select(channel.c.code, channel.c.id, channel.c.group_code, channel.c.is_derived)
        ).all()
        incomers = [row.id for row in rows if row.group_code == "incomer"]
        derived = [row for row in rows if row.is_derived]
        if len(incomers) != 1 or len(derived) != 1:
            raise ValueError("the plant needs exactly one incomer and one derived channel")
        return cls(
            ids={row.code: row.id for row in rows},
            derived_codes=frozenset(row.code for row in derived),
            incomer_id=incomers[0],
            derived_id=derived[0].id,
            load_ids=tuple(
                row.id for row in rows if row.group_code != "incomer" and not row.is_derived
            ),
        )


def ingest(conn: Connection, batch: IngestBatch) -> IngestResult:
    channels = _Channels.load(conn)
    _validate(batch, channels)

    rows = [
        {
            "channel_id": channels.ids[reading.channel],
            "ts": reading.ts,
            "kw": reading.kw,
            "kvar": reading.kvar,
        }
        for reading in batch.readings
    ]
    inserted = 0
    if rows:
        inserted = conn.execute(sqlite_insert(reading_1min).on_conflict_do_nothing(), rows).rowcount
        first_ts = min(reading.ts for reading in batch.readings)
        last_ts = max(reading.ts for reading in batch.readings)
        _derive_misc(conn, channels, first_ts, last_ts)
    _store_motor_readings(conn, batch)
    _store_heats(conn, batch)
    _store_shift_production(conn, batch)
    return IngestResult(inserted=inserted, duplicates=len(rows) - inserted)


def _validate(batch: IngestBatch, channels: _Channels) -> None:
    """Check the whole batch before writing anything, so a bad batch leaves no partial data."""
    for reading in batch.readings:
        if reading.channel not in channels.ids:
            raise ValueError(f"unknown channel {reading.channel!r} at {reading.ts}")
        if reading.channel in channels.derived_codes:
            raise ValueError(
                f"channel {reading.channel} is derived from the incomer and cannot be ingested"
            )
        if reading.kw < 0:
            raise ValueError(
                f"negative power {reading.kw} kW on channel {reading.channel} at {reading.ts}"
            )
        if reading.kvar is not None and not math.isfinite(reading.kvar):
            raise ValueError(
                f"reactive power {reading.kvar} kVAr on channel {reading.channel} at {reading.ts} "
                "is not a number"
            )
        if reading.ts % 60:
            raise ValueError(
                f"reading on channel {reading.channel} at {reading.ts} is not aligned to the minute"
            )


def _derive_misc(conn: Connection, channels: _Channels, first_ts: int, last_ts: int) -> None:
    """MISC = incomer minus the metered loads, for every minute where all of them are stored."""
    incomer = reading_1min.alias("incomer")
    load = reading_1min.alias("load")
    complete_minutes = (
        select(
            literal(channels.derived_id),
            incomer.c.ts,
            incomer.c.kw - func.sum(load.c.kw),
        )
        .select_from(incomer.join(load, load.c.ts == incomer.c.ts))
        .where(
            incomer.c.channel_id == channels.incomer_id,
            incomer.c.ts.between(first_ts, last_ts),
            load.c.channel_id.in_(channels.load_ids),
        )
        .group_by(incomer.c.ts, incomer.c.kw)
        .having(func.count(load.c.channel_id) == len(channels.load_ids))
    )
    conn.execute(
        sqlite_insert(reading_1min)
        .from_select(["channel_id", "ts", "kw"], complete_minutes)
        .on_conflict_do_nothing()
    )


def _store_motor_readings(conn: Connection, batch: IngestBatch) -> None:
    if not batch.motor_readings:
        return
    conn.execute(
        sqlite_insert(motor_reading).on_conflict_do_nothing(),
        [
            {"motor_id": r.motor_id, "ts": r.ts, "vib_mm_s": r.vib_mm_s, "temp_c": r.temp_c}
            for r in batch.motor_readings
        ],
    )


def _store_heats(conn: Connection, batch: IngestBatch) -> None:
    if not batch.heats:
        return
    conn.execute(
        sqlite_insert(heat).on_conflict_do_nothing(),
        [
            {
                "id": h.heat_id,
                "furnace_code": h.furnace,
                "alloy": h.alloy,
                "charge_t": h.charge_t,
                "liquid_t": h.liquid_t,
                "start_ts": h.start_ts,
                "melt_min": h.melt_min,
                "hold_min": h.hold_min,
                "lid_open_min": h.lid_open_min,
                "tap_ts": h.tap_ts,
                "kwh": h.kwh,
                "tap_temp_c": h.tap_temp_c,
                "scrap_grade": h.scrap_grade,
            }
            for h in batch.heats
        ],
    )


def _store_shift_production(conn: Connection, batch: IngestBatch) -> None:
    if not batch.shift_production:
        return
    conn.execute(
        sqlite_insert(shift_production).on_conflict_do_nothing(),
        [
            {
                "date": record.date.isoformat(),
                "shift": record.shift,
                "planned_t": record.planned_t,
                "liquid_t": record.liquid_t,
                "good_castings_t": record.good_castings_t,
                "rejected_t": record.rejected_t,
                "sg_share": record.sg_share,
                "ambient_c": record.ambient_c,
            }
            for record in batch.shift_production
        ],
    )
