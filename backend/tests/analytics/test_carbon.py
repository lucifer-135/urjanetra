from pathlib import Path

import pytest

from urjanetra.analytics.carbon import carbon_summary, scope1_kg, scope2_kg, weekly_intensity
from urjanetra.domain.config import load_plant_config
from urjanetra.store.db import make_engine


def test_scope2() -> None:
    assert scope2_kg(1000.0, load_plant_config()) == pytest.approx(727.0)


def test_scope1_from_diesel() -> None:
    assert scope1_kg(100.0) == pytest.approx(268.0)


@pytest.mark.slow
def test_month_intensity(demo_story: Path) -> None:
    plant = load_plant_config()
    engine = make_engine(demo_story)
    with engine.connect() as conn:
        summary = carbon_summary(conn, plant, 1, 28)
        with_diesel = carbon_summary(conn, plant, 1, 28, diesel_litres=1000.0)
    engine.dispose()

    assert summary.kg_per_t == pytest.approx(675, abs=20)
    assert summary.scope1_kg == 0.0
    assert summary.scope2_kg == pytest.approx(summary.kwh * plant.emission_kg_per_kwh)
    assert with_diesel.scope1_kg == pytest.approx(2680.0)
    assert with_diesel.kg_per_t is not None and summary.kg_per_t is not None
    assert with_diesel.kg_per_t > summary.kg_per_t


@pytest.mark.slow
def test_intensity_falls_after_the_improvements(demo_story: Path) -> None:
    engine = make_engine(demo_story)
    with engine.connect() as conn:
        weeks = weekly_intensity(conn, load_plant_config(), 112)
    engine.dispose()

    first_month = [week.kg_per_t for week in weeks[:4] if week.kg_per_t is not None]
    last_month = [week.kg_per_t for week in weeks[-4:] if week.kg_per_t is not None]
    assert [week.week for week in weeks] == list(range(1, 17))
    # Plant SEC in weeks 13-16 is at least 10% below the learning weeks (R7), and so is CO2.
    assert sum(last_month) / len(last_month) < 0.9 * sum(first_month) / len(first_month)
