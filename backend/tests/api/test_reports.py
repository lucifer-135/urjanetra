import csv
import io

import pytest
from fastapi.testclient import TestClient

from urjanetra.domain.config import load_plant_config

# The short test seed covers Monday 5 and Tuesday 6 January 2026.
SEEDED = {"from": "2026-01-05", "to": "2026-01-06"}


def test_carbon_report_for_the_seeded_days(client: TestClient) -> None:
    report = client.get("/api/carbon", params=SEEDED).json()
    with_diesel = client.get("/api/carbon", params={**SEEDED, "diesel_litres": 100}).json()

    assert report["scope1_kg"] == 0.0
    assert report["scope2_kg"] == pytest.approx(
        report["kwh"] * load_plant_config().emission_kg_per_kwh
    )
    assert report["kg_per_t"] == pytest.approx(report["scope2_kg"] / report["liquid_t"], rel=1e-6)
    assert [week["week"] for week in report["weeks"]] == [1]
    assert with_diesel["scope1_kg"] == pytest.approx(268.0)


def test_carbon_report_needs_a_forward_period(client: TestClient) -> None:
    response = client.get("/api/carbon", params={"from": "2026-01-06", "to": "2026-01-05"})

    assert response.status_code == 422


def test_carbon_csv_has_a_row_per_day(client: TestClient) -> None:
    response = client.get("/api/export/carbon.csv", params=SEEDED)
    rows = list(csv.DictReader(io.StringIO(response.text)))

    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]
    assert [row["date"] for row in rows] == ["2026-01-05", "2026-01-06"]
    assert float(rows[0]["scope2_kg"]) > 0


def test_savings_csv_lists_verified_days_only(client: TestClient) -> None:
    # Verification starts after the learning phase, so the short seed has no verified days.
    response = client.get("/api/export/savings.csv")

    assert response.status_code == 200
    header = (
        "date,state,counted,adjusted_baseline_kwh,actual_kwh,avoided_kwh,energy_saving_inr,"
        "tod_saving_inr,kg_co2_avoided"
    )
    assert response.text.splitlines() == [header]


def test_an_unknown_report_is_refused(client: TestClient) -> None:
    assert client.get("/api/export/payroll.csv").status_code == 422


def test_event_log_is_intact_after_seeding(client: TestClient) -> None:
    chain = client.get("/api/audit/chain").json()

    assert chain["events"] > 0
    assert chain["intact"] is True
