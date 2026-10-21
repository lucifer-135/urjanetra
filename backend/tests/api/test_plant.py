import pytest
from fastapi.testclient import TestClient


def test_plant(client: TestClient) -> None:
    plant = client.get("/api/plant").json()

    assert len(plant["channels"]) == 8
    assert len(plant["motors"]) == 3
    assert [segment["slot"] for segment in plant["tariff_segments"]] == [
        "normal",
        "peak",
        "solar",
        "normal",
        "peak",
        "normal",
    ]
    prices = {segment["slot"]: segment["price_inr_per_kwh"] for segment in plant["tariff_segments"]}
    assert prices == pytest.approx({"normal": 7.5, "peak": 9.0, "solar": 6.0})
    assert [shift["name"] for shift in plant["shifts"]] == ["A", "B", "C"]
    assert plant["demand_limit_kw"] == 1187
