import pytest
from sqlalchemy import Connection, func, select

from urjanetra.domain.batch import IngestBatch, PowerReading, encode_batch
from urjanetra.domain.time import day_start_ts
from urjanetra.ingest.mqtt_subscriber import handle_message
from urjanetra.store.tables import reading_1min

# Day 113 comes after the seeded story, where the edge demo's plant runs.
MINUTE_TS = day_start_ts(113) + 10 * 3600
LOADS_KW = {"F1": 400.0, "F2": 0.0, "AIR": 22.0, "SAND": 15.0, "FETT": 10.0, "PUMP": 12.0}


def minute_payload(ts: int) -> bytes:
    readings = [PowerReading(code, ts, kw) for code, kw in LOADS_KW.items()]
    readings.append(PowerReading("INC", ts, sum(LOADS_KW.values()) + 5.0))
    return encode_batch(IngestBatch(readings=tuple(readings)))


def stored_rows(conn: Connection) -> int:
    count: int = conn.execute(select(func.count()).select_from(reading_1min)).scalar_one()
    return count


def test_subscriber_ingests_batch(conn: Connection) -> None:
    result = handle_message(conn, minute_payload(MINUTE_TS))

    assert (result.inserted, result.duplicates) == (7, 0)
    # The seven metered channels and MISC, which ingestion derives from them.
    assert stored_rows(conn) == 8


def test_duplicate_batches_ignored(conn: Connection) -> None:
    handle_message(conn, minute_payload(MINUTE_TS))

    again = handle_message(conn, minute_payload(MINUTE_TS))

    assert (again.inserted, again.duplicates) == (0, 7)
    assert stored_rows(conn) == 8


def test_invalid_payload_is_rejected(conn: Connection) -> None:
    with pytest.raises(ValueError):
        handle_message(conn, b"not a batch")

    assert stored_rows(conn) == 0
