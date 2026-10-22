import hashlib
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Connection, Table, func, select

from urjanetra.cli import main
from urjanetra.domain.time import day_start_ts
from urjanetra.runtime.clock import SimClock
from urjanetra.runtime.pipeline import load_context
from urjanetra.runtime.story import (
    SeedReport,
    branch_at,
    reset_runtime,
    seed_story,
    step_live,
)
from urjanetra.store.db import make_engine
from urjanetra.store.tables import channel, reading_1min, shift_energy, shift_production

SHORT_DAYS = 2


def table_digest(path: Path, query: str) -> str:
    engine = make_engine(path)
    with engine.connect() as conn:
        rows = conn.exec_driver_sql(query).all()
    engine.dispose()
    return hashlib.sha256(repr(rows).encode()).hexdigest()


def count(conn: Connection, table: Table) -> int:
    return conn.execute(select(func.count()).select_from(table)).scalar_one()


@pytest.fixture
def runtime_conn(tmp_path: Path) -> Iterator[Connection]:
    seed_story(tmp_path, days=SHORT_DAYS)
    engine = make_engine(reset_runtime(tmp_path))
    with engine.begin() as conn:
        yield conn
    engine.dispose()


def test_short_seed_writes_both_databases(tmp_path: Path) -> None:
    report = seed_story(tmp_path, days=SHORT_DAYS)

    assert report.days == SHORT_DAYS
    assert report.story_path.exists() and report.counterfactual_path.exists()
    engine = make_engine(report.story_path)
    with engine.connect() as conn:
        assert count(conn, reading_1min) == SHORT_DAYS * 1440 * 8
        assert count(conn, shift_production) == SHORT_DAYS * 3
        assert count(conn, shift_energy) > 0
        assert SimClock(conn).now() == day_start_ts(SHORT_DAYS + 1)
    engine.dispose()


def test_seed_is_deterministic(tmp_path: Path) -> None:
    first = seed_story(tmp_path / "first", days=SHORT_DAYS + 1)
    second = seed_story(tmp_path / "second", days=SHORT_DAYS + 1)
    query = "SELECT * FROM shift_energy ORDER BY date, shift, group_code"

    assert table_digest(first.story_path, query) == table_digest(second.story_path, query)


def test_branch_deletes_future(runtime_conn: Connection) -> None:
    ctx = load_context(runtime_conn)
    branch_point = day_start_ts(2) + 12 * 3600

    branch_at(ctx, branch_point)

    latest = runtime_conn.execute(select(func.max(reading_1min.c.ts))).scalar_one()
    assert latest < branch_point
    assert SimClock(runtime_conn).mode() == "live"
    assert SimClock(runtime_conn).now() == branch_point


def test_live_step(runtime_conn: Connection) -> None:
    ctx = load_context(runtime_conn)
    branch_point = day_start_ts(2) + 12 * 3600
    branch_at(ctx, branch_point)

    step_live(ctx, 60)

    rows = runtime_conn.execute(
        select(channel.c.code, func.count())
        .join(reading_1min, reading_1min.c.channel_id == channel.c.id)
        .where(reading_1min.c.ts >= branch_point)
        .group_by(channel.c.code)
    ).all()
    assert len(rows) == 8
    assert all(minutes == 60 for _, minutes in rows)
    assert SimClock(runtime_conn).now() == branch_point + 3600


def test_step_live_needs_live_mode(runtime_conn: Connection) -> None:
    with pytest.raises(RuntimeError, match="Live mode"):
        step_live(load_context(runtime_conn), 60)


def test_reset_restores_story(tmp_path: Path) -> None:
    seed_story(tmp_path, days=SHORT_DAYS)
    engine = make_engine(reset_runtime(tmp_path))
    with engine.begin() as conn:
        ctx = load_context(conn)
        branch_at(ctx, day_start_ts(2) + 12 * 3600)
        step_live(ctx, 30)
    engine.dispose()

    runtime = reset_runtime(tmp_path)

    assert runtime.read_bytes() == (tmp_path / "story.sqlite").read_bytes()


def test_cli_seed(tmp_path: Path) -> None:
    exit_code = main(["seed", "--out", str(tmp_path), "--days", "1"])

    assert exit_code == 0
    assert (tmp_path / "story.sqlite").exists()


@pytest.mark.slow
def test_full_seed(full_seed: SeedReport) -> None:
    report = full_seed
    engine = make_engine(report.story_path)
    with engine.connect() as conn:
        assert count(conn, reading_1min) == 112 * 1440 * 8
        assert count(conn, shift_production) == 112 * 3
    engine.dispose()

    # Event E1 (+8 kW on the compressor from day 38 14:20) is in the story only. The story's
    # decisions change the compressor too, so each run is compared with itself, before and
    # after 14:20, in hours without a break.
    rupture = day_start_ts(38) + (14 * 60 + 20) * 60
    steps = {}
    for path in (report.story_path, report.counterfactual_path):
        engine = make_engine(path)
        with engine.connect() as conn:
            before, after = (
                conn.exec_driver_sql(
                    "SELECT AVG(r.kw) FROM reading_1min r JOIN channel c ON c.id = r.channel_id "
                    f"WHERE c.code = 'AIR' AND r.ts >= {first} AND r.ts < {last}"
                ).scalar_one()
                for first, last in ((rupture - 80 * 60, rupture), (rupture, rupture + 100 * 60))
            )
        engine.dispose()
        steps[path.name] = after - before
    assert steps["story.sqlite"] == pytest.approx(8, abs=0.5)
    assert steps["counterfactual.sqlite"] == pytest.approx(0, abs=0.5)
