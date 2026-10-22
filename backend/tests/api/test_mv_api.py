import shutil
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from urjanetra.api.app import create_app
from urjanetra.domain.time import SIM_DAY_1, day_start_ts
from urjanetra.runtime.story import SeedReport
from urjanetra.settings import Settings

HOUR = 3600


def test_mv_during_learning(client: TestClient) -> None:
    days = client.get("/api/mv/days")
    summary = client.get("/api/mv/summary")

    assert days.status_code == 200, days.text
    assert days.json() == []
    assert summary.status_code == 200, summary.text
    body = summary.json()
    assert body["counted_days"] == 0
    assert body["guardrail"] is None
    assert body["model_quality"] is None


@pytest.mark.slow
def test_mv_counted_as_of(full_seed: SeedReport, tmp_path: Path) -> None:
    shutil.copyfile(full_seed.story_path, tmp_path / "story.sqlite")
    app = create_app(Settings(data_dir=tmp_path, frontend_dist=tmp_path / "no-frontend"))
    with TestClient(app) as client:

        def days(as_of: int | None = None) -> list[dict[str, object]]:
            params = {} if as_of is None else {"as_of": as_of}
            response = client.get("/api/mv/days", params=params)
            assert response.status_code == 200, response.text
            rows: list[dict[str, object]] = response.json()
            return rows

        final = days()
        first_holds = next(row for row in final if row["state"] == "holds")
        holds_day = (date.fromisoformat(str(first_holds["date"])) - SIM_DAY_1).days + 1
        # A production date is verified when its night shift ends, at 06:00 the next day.
        recorded = day_start_ts(holds_day + 1) + 6 * HOUR
        before, after = days(recorded - 60), days(recorded)
        summary = client.get("/api/mv/summary").json()

    assert before and not any(row["counted"] for row in before)
    assert [row["date"] for row in after] == [row["date"] for row in before] + [first_holds["date"]]
    assert all(row["counted"] for row in after)
    assert summary["counted_days"] == sum(1 for row in final if row["counted"])
    assert summary["model_quality"]["cv_rmse"] <= 0.10
    assert abs(summary["model_quality"]["nmbe"]) <= 0.02
