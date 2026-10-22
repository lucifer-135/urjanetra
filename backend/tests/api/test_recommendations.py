import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from urjanetra.api.app import create_app
from urjanetra.domain.config import load_plant_config
from urjanetra.domain.time import day_start_ts
from urjanetra.settings import Settings
from urjanetra.store.db import make_engine
from urjanetra.workflow.catalogue import load_catalogue
from urjanetra.workflow.constraints import ConstraintContext
from urjanetra.workflow.recommend import Finding, recommend


@pytest.fixture
def client_with_proposal(tmp_path: Path, seeded_story: Path) -> Iterator[tuple[TestClient, int]]:
    """The seeded story with one proposed holding-time recommendation on day 2."""
    story = tmp_path / "story.sqlite"
    shutil.copyfile(seeded_story, story)
    found_ts = day_start_ts(2) + 8 * 3600
    engine = make_engine(story)
    with engine.begin() as conn:
        context = ConstraintContext(load_plant_config(), found_ts, {}, None)
        finding = Finding("A3", None, "waste_event", None, {}, 400.0, 3000.0, {}, "approve")
        [rec_id] = recommend(conn, [finding], load_catalogue(), context, found_ts)
    engine.dispose()
    app = create_app(Settings(data_dir=tmp_path, frontend_dist=tmp_path / "no-frontend"))
    with TestClient(app) as client:
        yield client, rec_id


def test_api_decision_needs_live_mode(client_with_proposal: tuple[TestClient, int]) -> None:
    client, rec_id = client_with_proposal

    response = client.post(f"/api/recommendations/{rec_id}/decision", json={"decision": "approve"})

    assert response.status_code == 409
    assert "Live mode" in response.json()["message"]


def test_api_decision_409(client_with_proposal: tuple[TestClient, int]) -> None:
    client, rec_id = client_with_proposal
    client.post("/api/sim/mode", json={"mode": "live"})

    first = client.post(f"/api/recommendations/{rec_id}/decision", json={"decision": "approve"})
    second = client.post(f"/api/recommendations/{rec_id}/decision", json={"decision": "approve"})

    assert first.status_code == 200, first.text
    assert first.json()["status"] == "approved"
    assert second.status_code == 409
    assert second.json()["message"].startswith("This recommendation was already approved")


def test_api_lists_and_audits(client_with_proposal: tuple[TestClient, int]) -> None:
    client, rec_id = client_with_proposal

    listed = client.get("/api/recommendations").json()
    detail = client.get(f"/api/recommendations/{rec_id}").json()
    audit = client.get("/api/audit", params={"entity_type": "recommendation"}).json()

    assert [rec["id"] for rec in listed if rec["action_code"] == "A3"] == [rec_id]
    assert detail["status"] == "proposed"
    assert detail["title"].startswith("Set a furnace holding-time target")
    assert detail["constraint_report"]["passed"] is True
    assert any(event["entity_id"] == rec_id for event in audit)
    assert client.get("/api/recommendations/999999").status_code == 404
