import shutil
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, select

from urjanetra.analytics.health import days_to_alarm, health_for_day, score_from_z
from urjanetra.api.app import create_app
from urjanetra.domain.time import LEARNING_DAYS, SIM_DAY_1, day_start_ts
from urjanetra.settings import Settings
from urjanetra.sim.scenario import load_scenario
from urjanetra.store.db import make_engine
from urjanetra.store.tables import motor_health


@pytest.mark.parametrize(("z", "score"), [(1, 100), (2, 100), (6, 50), (10, 0), (12, 0)])
def test_score_from_z(z: float, score: float) -> None:
    assert score_from_z(z) == pytest.approx(score)


def test_learning_state(conn: Connection) -> None:
    health = health_for_day(conn, None, "M-SAND", 20)

    assert health.state == "learning"
    assert health.score is None


def test_days_to_alarm() -> None:
    medians = [3.0, 3.1, 3.2, 3.3, 3.4, 3.5, 3.6]

    assert days_to_alarm(medians, 4.5) == pytest.approx(9.0)


def test_not_rising() -> None:
    assert days_to_alarm([2.0] * 7, 4.5) is None


def states(story: Path, motor_id: str) -> dict[int, str]:
    engine = make_engine(story)
    with engine.connect() as connection:
        rows = connection.execute(
            select(motor_health.c.date, motor_health.c.state).where(
                motor_health.c.motor_id == motor_id
            )
        ).all()
    engine.dispose()
    return {(date.fromisoformat(day_date) - SIM_DAY_1).days + 1: state for day_date, state in rows}


@pytest.mark.slow
def test_e2_lead_time(demo_story: Path) -> None:
    # Without a repair, the worn bearing reaches the alarm level on the scenario's alarm day.
    e2 = next(event for event in load_scenario("demo").events if event.code == "E2")
    alarm_day = int(e2.params["alarm_day"])

    by_day = states(demo_story, "M-SAND")

    first_warning = min(day for day, state in by_day.items() if state == "warning")
    assert first_warning <= alarm_day - 7
    assert all(by_day[day] == "learning" for day in range(1, LEARNING_DAYS + 1))


@pytest.mark.slow
def test_healthy_motor_stays_healthy(demo_story: Path) -> None:
    by_day = states(demo_story, "M-AIR")

    later = [by_day[day] for day in range(LEARNING_DAYS + 1, 113)]
    assert set(later) <= {"healthy", "watch"}


@pytest.mark.slow
def test_machines_endpoint(demo_story: Path, tmp_path: Path) -> None:
    shutil.copyfile(demo_story, tmp_path / "story.sqlite")
    app = create_app(Settings(data_dir=tmp_path, frontend_dist=tmp_path / "no-frontend"))

    with TestClient(app) as client:
        client.post("/api/sim/seek", json={"day": 72, "time": "12:00"})
        machines = client.get("/api/machines").json()
        series = client.get(
            "/api/machines/M-SAND/series",
            params={"from": day_start_ts(72), "to": day_start_ts(73)},
        )
        unknown = client.get(
            "/api/machines/M-NONE/series",
            params={"from": day_start_ts(72), "to": day_start_ts(73)},
        )

    sand = next(m for m in machines if m["motor_id"] == "M-SAND")
    # Health for a day is assessed when the day ends, so at noon the latest is yesterday's.
    assert sand["latest"]["date"] == "2026-03-16"
    assert len(sand["history"]) == 14
    assert series.status_code == 200
    body = series.json()
    assert body["ts"] and max(body["ts"]) < day_start_ts(72) + 12 * 3600
    assert len(body["vib_mm_s"]) == len(body["ts"]) == len(body["kw"])
    assert unknown.status_code == 404
