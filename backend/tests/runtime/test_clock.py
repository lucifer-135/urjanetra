from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Connection

from urjanetra.runtime.clock import SimClock
from urjanetra.store.db import create_schema, make_engine


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[Connection]:
    engine = make_engine(tmp_path / "clock.sqlite")
    create_schema(engine)
    with engine.begin() as connection:
        yield connection
    engine.dispose()


def test_clock_round_trip(conn: Connection) -> None:
    clock = SimClock(conn)

    clock.set_now(1_767_551_400)
    clock.set_now(1_767_555_000)

    assert clock.now() == 1_767_555_000


def test_mode_defaults_to_story(conn: Connection) -> None:
    clock = SimClock(conn)

    assert clock.mode() == "story"
    clock.set_mode("live")
    assert clock.mode() == "live"


def test_now_before_seeding_is_an_error(conn: Connection) -> None:
    with pytest.raises(RuntimeError, match="seed"):
        SimClock(conn).now()
