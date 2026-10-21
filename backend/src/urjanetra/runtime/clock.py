"""The simulation clock and other runtime state, stored in the sim_state table."""

from typing import Literal

from sqlalchemy import Connection, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from urjanetra.store.tables import sim_state

Mode = Literal["story", "live"]
MODES: tuple[Mode, ...] = ("story", "live")


def get_state(conn: Connection, key: str) -> str | None:
    value: str | None = conn.execute(
        select(sim_state.c.value).where(sim_state.c.key == key)
    ).scalar_one_or_none()
    return value


def set_state(conn: Connection, key: str, value: str) -> None:
    insert = sqlite_insert(sim_state).values(key=key, value=value)
    conn.execute(insert.on_conflict_do_update(index_elements=["key"], set_={"value": value}))


class SimClock:
    """Simulated time and mode. Story mode replays seeded data; Live mode simulates forward."""

    def __init__(self, conn: Connection) -> None:
        self._conn = conn

    def now(self) -> int:
        value = get_state(self._conn, "now")
        if value is None:
            raise RuntimeError("the sim clock has not been set; seed the story first")
        return int(value)

    def set_now(self, ts: int) -> None:
        set_state(self._conn, "now", str(ts))

    def mode(self) -> Mode:
        value = get_state(self._conn, "mode") or "story"
        if value not in MODES:
            raise RuntimeError(f"unknown sim mode {value!r} in sim_state")
        return value

    def set_mode(self, mode: Mode) -> None:
        set_state(self._conn, "mode", mode)
