from fastapi.testclient import TestClient

from urjanetra.domain.time import day_start_ts

HOUR = 3600


def test_api_summary(client: TestClient) -> None:
    response = client.get("/api/kpis/summary", params={"period": "week"})

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["period"] == "week"
    assert body["from_ts"] == day_start_ts(1)
    # The story was seeded for 2 days, so the week so far ends with the clock.
    assert body["to_ts"] == day_start_ts(3)
    assert 700 < body["sec_plant"] < 1200
    assert 0 <= body["peak_share"] <= 1


def test_api_summary_today(client: TestClient) -> None:
    client.post("/api/sim/seek", json={"day": 2, "time": "12:00"})

    body = client.get("/api/kpis/summary", params={"period": "today"}).json()

    assert body["from_ts"] == day_start_ts(2)
    assert body["to_ts"] == day_start_ts(2) + 12 * HOUR
    # Shift A ends at 14:00, so no shift of the day has finished: no rejection rate yet.
    assert body["reject_rate"] is None


def test_api_summary_unknown_period(client: TestClient) -> None:
    response = client.get("/api/kpis/summary", params={"period": "year"})

    assert response.status_code == 422
    assert "period" in response.json()["message"]


def test_api_shifts_as_of(client: TestClient) -> None:
    client.post("/api/sim/seek", json={"day": 2, "time": "12:00"})

    response = client.get("/api/kpis/shifts", params={"from_day": 1, "to_day": 2})

    assert response.status_code == 200, response.text
    rows = response.json()
    # Day 1's shift C ends at 06:00 on day 2; day 2's shift A is still running at noon.
    assert [(row["date"], row["shift"]) for row in rows] == [
        ("2026-01-05", "A"),
        ("2026-01-05", "B"),
        ("2026-01-05", "C"),
    ]
    assert all(row["working"] == 1.0 for row in rows)
    assert all(row["kwh_total"] > 0 for row in rows)


def test_api_shifts_bad_range(client: TestClient) -> None:
    response = client.get("/api/kpis/shifts", params={"from_day": 2, "to_day": 1})

    assert response.status_code == 422
    assert response.json()["message"] == "The last day must not be before the first day."
