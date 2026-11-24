from itertools import pairwise

import pytest
from fastapi.testclient import TestClient

from urjanetra.domain.time import day_start_ts

DAY = 86_400


def series(
    client: TestClient, start: int, end: int, channels: str | None = None
) -> tuple[str, dict[str, list[int]]]:
    params: dict[str, str | int] = {"from": start, "to": end}
    if channels:
        params["channels"] = channels
    response = client.get("/api/energy/series", params=params)
    assert response.status_code == 200, response.text
    body = response.json()
    return body["resolution"], {line["channel"]: line["ts"] for line in body["series"]}


@pytest.mark.parametrize(
    ("span_days", "resolution", "step_seconds"),
    [(1, "1m", 60), (7, "15m", 900), (14, "1h", 3600)],
)
def test_energy_downsampling(
    client: TestClient, span_days: int, resolution: str, step_seconds: int
) -> None:
    start = day_start_ts(1)

    found_resolution, by_channel = series(client, start, start + span_days * DAY, "AIR")

    assert found_resolution == resolution
    assert {later - earlier for earlier, later in pairwise(by_channel["AIR"])} == {step_seconds}


def test_as_of(client: TestClient) -> None:
    noon = day_start_ts(2) + 12 * 3600
    client.post("/api/sim/seek", json={"day": 2, "time": "12:00"})

    _, by_channel = series(client, day_start_ts(2), day_start_ts(3))

    timestamps = [ts for line in by_channel.values() for ts in line]
    assert len(by_channel) == 8
    assert timestamps
    assert max(timestamps) < noon


def test_demand_summary_of_a_day(client: TestClient) -> None:
    response = client.get(
        "/api/energy/demand", params={"from": day_start_ts(2), "to": day_start_ts(3)}
    )

    assert response.status_code == 200, response.text
    body = response.json()
    # The APFC panel holds 0.99 while it works.
    assert body["power_factor"] == pytest.approx(0.99, abs=0.005)
    assert 0 < body["max_kva"] < body["target_kva"] == 1000
    assert day_start_ts(2) <= body["max_kva_ts"] < day_start_ts(3)
    assert [day["date"] for day in body["days"]] == ["2026-01-06"]
    assert body["days"][0]["max_kva"] == pytest.approx(body["max_kva"])


def test_demand_summary_needs_a_range(client: TestClient) -> None:
    response = client.get(
        "/api/energy/demand", params={"from": day_start_ts(3), "to": day_start_ts(2)}
    )

    assert response.status_code == 422


def test_unknown_channel(client: TestClient) -> None:
    response = client.get(
        "/api/energy/series",
        params={"from": day_start_ts(1), "to": day_start_ts(2), "channels": "XYZ"},
    )

    assert response.status_code == 422
    assert "XYZ" in response.json()["message"]


def test_heats_as_of(client: TestClient) -> None:
    noon = day_start_ts(2) + 12 * 3600
    client.post("/api/sim/seek", json={"day": 2, "time": "12:00"})

    heats = client.get("/api/heats", params={"from": day_start_ts(2), "to": day_start_ts(3)}).json()

    assert heats
    assert all(heat["tap_ts"] < noon for heat in heats)
    assert all(heat["kwh_per_t"] > 0 for heat in heats)
    assert {heat["scrap_grade"] for heat in heats} <= {"clean", "mixed", "rusty"}
    # Operators tap about 20 °C above target, so most heats carry some superheat.
    assert sum(heat["superheat_kwh"] > 0 for heat in heats) > len(heats) / 2
