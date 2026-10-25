import shutil
from pathlib import Path

from fastapi.testclient import TestClient

from urjanetra.api.app import create_app
from urjanetra.domain.time import day_start_ts
from urjanetra.runtime.clock import SimClock
from urjanetra.settings import Settings
from urjanetra.store.db import make_engine


def set_clock(database: Path, ts: int) -> None:
    engine = make_engine(database)
    with engine.begin() as conn:
        SimClock(conn).set_now(ts)
    engine.dispose()


def full_length_story(tmp_path: Path, seeded_story: Path) -> None:
    """The short test seed, with its clock moved to the end of the whole story (day 112)."""
    shutil.copyfile(seeded_story, tmp_path / "story.sqlite")
    set_clock(tmp_path / "story.sqlite", day_start_ts(113))


def test_startup_copies_seed(tmp_path: Path, seeded_story: Path) -> None:
    full_length_story(tmp_path, seeded_story)
    # A runtime database left over from earlier visitors, which start-up must replace.
    shutil.copyfile(tmp_path / "story.sqlite", tmp_path / "runtime.sqlite")
    set_clock(tmp_path / "runtime.sqlite", day_start_ts(20))

    app = create_app(Settings(data_dir=tmp_path, frontend_dist=tmp_path / "no-frontend"))
    with TestClient(app) as client:
        status = client.get("/api/sim").json()

    assert (tmp_path / "runtime.sqlite").exists()
    assert (status["mode"], status["day"]) == ("story", 66)
    # 10:30, before the scripted approval at 11:00, so one decision is waiting.
    assert status["now_ts"] == day_start_ts(66) + (10 * 60 + 30) * 60


def test_reset_returns_to_the_landing_day(tmp_path: Path, seeded_story: Path) -> None:
    full_length_story(tmp_path, seeded_story)
    app = create_app(Settings(data_dir=tmp_path, frontend_dist=tmp_path / "no-frontend"))

    with TestClient(app) as client:
        client.post("/api/sim/seek", json={"day": 90})
        status = client.post("/api/sim/reset").json()

    assert (status["mode"], status["day"]) == ("story", 66)
