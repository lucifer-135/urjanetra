"""The append-only event log: every recommendation change, with who made it and when.

Each event carries the hash of the one written before it and a hash of its own fields, so a
record that is changed or removed afterwards breaks the chain (PRD.md F18). Going back in time
for Live mode removes the events after that time on purpose, and the chain is linked again
from the first removed one; an earlier change still shows.
"""

import hashlib
import json
import time

from sqlalchemy import Connection, RowMapping, delete, func, insert, select, update

from urjanetra.store.tables import event_log

# The "previous hash" of the first event.
GENESIS_HASH = "0" * 64


def append_event(
    conn: Connection,
    *,
    entity_type: str,
    entity_id: int,
    event_type: str,
    ts_sim: int,
    actor_role: str,
    actor_name: str,
    payload: dict[str, object],
    ts_wall: int | None = None,
) -> int:
    """Record one event. `ts_wall` defaults to the real time now."""
    fields = {
        "ts_sim": ts_sim,
        "ts_wall": int(time.time()) if ts_wall is None else ts_wall,
        "entity_type": entity_type,
        "entity_id": entity_id,
        "event_type": event_type,
        "actor_role": actor_role,
        "actor_name": actor_name,
        "payload_json": json.dumps(payload),
    }
    prev_hash = _last_hash(conn)
    result = conn.execute(
        insert(event_log).values(**fields, prev_hash=prev_hash, hash=_hash(prev_hash, fields))
    )
    key = result.inserted_primary_key
    if key is None:
        raise RuntimeError("the database did not return the id of the new event")
    return int(key[0])


def verify_chain(conn: Connection) -> bool:
    """Whether every event still links to the one before it and matches its own hash."""
    prev_hash = GENESIS_HASH
    for row in conn.execute(select(event_log).order_by(event_log.c.id)).mappings():
        if row["prev_hash"] != prev_hash or row["hash"] != _hash(prev_hash, _fields(row)):
            return False
        prev_hash = row["hash"]
    return True


def forget_events_from(conn: Connection, ts: int) -> None:
    """Remove the events at or after `ts` and link the remaining ones from the first gap."""
    first_removed = conn.execute(
        select(func.min(event_log.c.id)).where(event_log.c.ts_sim >= ts)
    ).scalar_one_or_none()
    if first_removed is None:
        return
    conn.execute(delete(event_log).where(event_log.c.ts_sim >= ts))
    prev_hash = _last_hash(conn, before_id=first_removed)
    later = conn.execute(
        select(event_log).where(event_log.c.id > first_removed).order_by(event_log.c.id)
    ).mappings()
    for row in later.all():
        new_hash = _hash(prev_hash, _fields(row))
        conn.execute(
            update(event_log)
            .where(event_log.c.id == row["id"])
            .values(prev_hash=prev_hash, hash=new_hash)
        )
        prev_hash = new_hash


def _last_hash(conn: Connection, before_id: int | None = None) -> str:
    query = select(event_log.c.hash).order_by(event_log.c.id.desc()).limit(1)
    if before_id is not None:
        query = query.where(event_log.c.id < before_id)
    last: str | None = conn.execute(query).scalar_one_or_none()
    return GENESIS_HASH if last is None else last


def _fields(row: RowMapping) -> dict[str, object]:
    return {
        name: row[name]
        for name in (
            "ts_sim",
            "ts_wall",
            "entity_type",
            "entity_id",
            "event_type",
            "actor_role",
            "actor_name",
            "payload_json",
        )
    }


def _hash(prev_hash: str, fields: dict[str, object]) -> str:
    text = json.dumps([prev_hash, fields], sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
