"""The gateway's outbox: batches wait here, on disk, until the broker acknowledges them.

A lost link or a gateway restart therefore loses no readings. Batches leave in the order they
arrived, so the server receives each meter's minutes in time order.
"""

import sqlite3
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from urjanetra.domain.batch import IngestBatch, encode_batch

_SCHEMA = """
CREATE TABLE IF NOT EXISTS outbox (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_ts INTEGER NOT NULL,
    payload BLOB NOT NULL
)
"""


@dataclass(frozen=True)
class OutboxItem:
    id: int
    # Wall-clock Unix seconds when the gateway stored the batch.
    created_ts: int
    # The batch's JSON form (`encode_batch`), exactly as it is published.
    payload: bytes


class Outbox:
    def __init__(self, path: Path) -> None:
        self._conn = sqlite3.connect(path)
        with self._conn:
            self._conn.execute(_SCHEMA)

    def append(self, batch: IngestBatch) -> int:
        """Store a batch and return its id; ids grow, so they also give the order."""
        with self._conn:
            cursor = self._conn.execute(
                "INSERT INTO outbox (created_ts, payload) VALUES (?, ?)",
                (int(time.time()), encode_batch(batch)),
            )
        if cursor.lastrowid is None:
            raise RuntimeError("SQLite did not return the new outbox row's id")
        return cursor.lastrowid

    def oldest(self, limit: int) -> list[OutboxItem]:
        rows = self._conn.execute(
            "SELECT id, created_ts, payload FROM outbox ORDER BY id LIMIT ?", (limit,)
        )
        return [OutboxItem(id=row[0], created_ts=row[1], payload=row[2]) for row in rows]

    def remove(self, ids: Sequence[int]) -> None:
        with self._conn:
            self._conn.executemany("DELETE FROM outbox WHERE id = ?", [(item,) for item in ids])

    def close(self) -> None:
        self._conn.close()
