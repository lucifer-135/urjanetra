"""The append-only event log: every recommendation change, with who made it and when."""

import json
import time

from sqlalchemy import Connection, insert

from urjanetra.store.tables import event_log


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
    result = conn.execute(
        insert(event_log).values(
            ts_sim=ts_sim,
            ts_wall=int(time.time()) if ts_wall is None else ts_wall,
            entity_type=entity_type,
            entity_id=entity_id,
            event_type=event_type,
            actor_role=actor_role,
            actor_name=actor_name,
            payload_json=json.dumps(payload),
        )
    )
    key = result.inserted_primary_key
    if key is None:
        raise RuntimeError("the database did not return the id of the new event")
    return int(key[0])
