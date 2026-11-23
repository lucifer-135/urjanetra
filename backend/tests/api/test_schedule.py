from fastapi.testclient import TestClient


def test_tariff_hours_to_compare_with(client: TestClient) -> None:
    tariffs = client.get("/api/schedule/tariffs").json()

    assert [tariff["id"] for tariff in tariffs] == ["model", "odisha", "jammu_kashmir"]
    assert tariffs[1]["segments"][-1] == {
        "slot": "peak",
        "start_minute": 1080,
        "end_minute": 1440,
        "price_inr_per_kwh": 9.0,
    }
    assert all(tariff["name"] and tariff["source"] for tariff in tariffs)


def test_a_day_planned_for_another_states_tariff_hours(client: TestClient) -> None:
    # The short seed covers days 1 and 2, so day 3 can be planned from their loads.
    result = client.get("/api/schedule/2026-01-07/tariffs/odisha").json()

    assert result["tariff_id"] == "odisha"
    assert result["plan"]["status"] in ("optimal", "feasible")
    assert result["plan"]["cost_inr"] < result["habit"]["cost_inr"]
    assert result["plan"]["shares"]["peak"] <= result["habit"]["shares"]["peak"]


def test_an_unknown_tariff_is_refused(client: TestClient) -> None:
    response = client.get("/api/schedule/2026-01-07/tariffs/atlantis")

    assert response.status_code == 404


def test_a_day_without_earlier_loads_cannot_be_compared(client: TestClient) -> None:
    response = client.get("/api/schedule/2026-01-05/tariffs/odisha")

    assert response.status_code == 422
