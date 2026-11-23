import pytest
from fastapi.testclient import TestClient


def test_retrofits_are_priced_from_the_measured_energy(client: TestClient) -> None:
    upgrades = client.get("/api/upgrades").json()

    assert upgrades["days"] >= 1
    assert [option["code"] for option in upgrades["retrofits"]] == ["U1", "U2", "U3", "U4"]
    for option in upgrades["retrofits"]:
        assert option["saving_kwh_per_year"] > 0
        assert option["payback_years"] == pytest.approx(
            option["cost_inr"] / option["saving_inr_per_year"]
        )


def test_rooftop_solar_and_a_battery_on_the_plants_own_load(client: TestClient) -> None:
    result = client.get("/api/upgrades/solar", params={"kwp": 200, "battery_kwh": 100}).json()

    assert result["grid_kwh_after"] < result["grid_kwh_before"]
    assert result["saving_inr_per_year"] > 0
    assert result["investment_inr"] == pytest.approx(200 * 40_000 + 100 * 20_000)
    assert result["payback_years"] == pytest.approx(
        result["investment_inr"] / result["saving_inr_per_year"]
    )
    assert result["co2_t_per_year"] > 0


def test_solar_sizes_must_be_sensible(client: TestClient) -> None:
    response = client.get("/api/upgrades/solar", params={"kwp": -5, "battery_kwh": 0})

    assert response.status_code == 422
