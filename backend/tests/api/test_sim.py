from fastapi.testclient import TestClient

from urjanetra.domain.time import day_start_ts


def test_sim_status_after_seeding(client: TestClient) -> None:
    status = client.get("/api/sim").json()

    assert status["mode"] == "story"
    assert status["day"] == 2
    assert status["phase"] == "learning"
    assert status["total_days"] == 112
    assert status["landing_day"] == 66
    assert len(status["chapters"]) == 10


def test_sim_seek(client: TestClient) -> None:
    assert client.post("/api/sim/seek", json={"day": 38}).status_code == 200

    status = client.get("/api/sim").json()

    assert status["day"] == 38
    assert status["week"] == 6
    assert status["phase"] == "improving"
    assert status["mode"] == "story"


def test_seek_to_a_time_of_day(client: TestClient) -> None:
    status = client.post("/api/sim/seek", json={"day": 2, "time": "12:00"}).json()

    assert status["now_ts"] == day_start_ts(2) + 12 * 3600


def test_seek_out_of_range(client: TestClient) -> None:
    response = client.post("/api/sim/seek", json={"day": 113})

    assert response.status_code == 422
    assert "112" in response.json()["message"]


def test_step_needs_live_mode(client: TestClient) -> None:
    response = client.post("/api/sim/step", json={"minutes": 60})

    assert response.status_code == 409
    assert "Live mode" in response.json()["message"]


def test_live_mode_then_step(client: TestClient) -> None:
    before = client.get("/api/sim").json()["now_ts"]

    assert client.post("/api/sim/mode", json={"mode": "live"}).json()["mode"] == "live"
    stepped = client.post("/api/sim/step", json={"minutes": 60}).json()

    assert stepped["now_ts"] == before + 3600


def test_back_to_story_needs_reset(client: TestClient) -> None:
    client.post("/api/sim/mode", json={"mode": "live"})

    response = client.post("/api/sim/mode", json={"mode": "story"})

    assert response.status_code == 409
    assert "Reset" in response.json()["message"]


def test_reset_returns_to_story(client: TestClient) -> None:
    client.post("/api/sim/mode", json={"mode": "live"})
    client.post("/api/sim/step", json={"minutes": 30})

    status = client.post("/api/sim/reset").json()

    assert status["mode"] == "story"
    assert status["day"] == 2
