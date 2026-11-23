import datetime as dt
from pathlib import Path

import pytest

from urjanetra.analytics.carbon import (
    MeltedHeat,
    allocate_to_heats,
    carbon_summary,
    heat_carbon,
    product_carbon,
    scope1_kg,
    scope2_kg,
    weekly_intensity,
)
from urjanetra.domain.config import Alloy, load_plant_config
from urjanetra.store.db import make_engine

DAY = dt.date(2026, 1, 5)


def test_scope2() -> None:
    assert scope2_kg(1000.0, load_plant_config()) == pytest.approx(727.0)


def test_scope1_from_diesel() -> None:
    assert scope1_kg(100.0) == pytest.approx(268.0)


def _melted(heat_id: str, alloy: Alloy, liquid_t: float, kwh: float) -> MeltedHeat:
    return MeltedHeat(heat_id, DAY, "F1", alloy, liquid_t, kwh)


def test_shared_energy_and_good_castings_follow_the_liquid_metal() -> None:
    heats = [_melted("H1", "grey", 1.0, 600.0), _melted("H2", "sg", 3.0, 2000.0)]

    rows = allocate_to_heats(heats, period_kwh=3400.0, good_t=2.4, plant=load_plant_config())

    # 800 kWh of the period is not in any heat: compressors, sand plant, pumps and lights.
    assert [row.shared_kwh for row in rows] == pytest.approx([200.0, 600.0])
    assert [row.good_t for row in rows] == pytest.approx([0.6, 1.8])
    assert sum(row.melting_kwh + row.shared_kwh for row in rows) == pytest.approx(3400.0)
    assert rows[0].scope2_kg == pytest.approx(800.0 * 0.727)


def test_no_heats_gives_no_rows() -> None:
    assert allocate_to_heats([], period_kwh=500.0, good_t=0.0, plant=load_plant_config()) == []


def test_products_add_their_heats_and_share_the_diesel() -> None:
    plant = load_plant_config()
    rows = allocate_to_heats(
        [
            _melted("H1", "grey", 1.0, 600.0),
            _melted("H2", "grey", 1.0, 600.0),
            _melted("H3", "sg", 2.0, 1300.0),
        ],
        period_kwh=3300.0,
        good_t=2.4,
        plant=plant,
    )

    grey, sg = product_carbon(rows, diesel_litres=100.0)

    assert (grey.alloy, grey.heats, sg.alloy, sg.heats) == ("grey", 2, "sg", 1)
    assert grey.liquid_t == pytest.approx(2.0)
    assert grey.good_t == pytest.approx(1.2)
    assert grey.melting_kwh == pytest.approx(1200.0)
    assert grey.shared_kwh == pytest.approx(400.0)
    # Diesel is shared by liquid metal too: half of 268 kg goes to grey iron.
    assert grey.scope1_kg == pytest.approx(134.0)
    assert grey.kg_per_good_t == pytest.approx((1600.0 * 0.727 + 134.0) / 1.2)
    assert grey.kwh_per_good_t == pytest.approx(1600.0 / 1.2)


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
def test_sg_iron_carries_more_carbon_than_grey_iron(demo_story: Path) -> None:
    # SG iron melts at 620 kWh/t against grey iron's 580 kWh/t (plant.yaml).
    plant = load_plant_config()
    engine = make_engine(demo_story)
    with engine.connect() as conn:
        summary = carbon_summary(conn, plant, 1, 28)
        grey, sg = product_carbon(heat_carbon(conn, plant, 1, 28), diesel_litres=0.0)
    engine.dispose()

    assert grey.kg_per_good_t is not None and sg.kg_per_good_t is not None
    assert grey.kg_per_good_t < sg.kg_per_good_t
    assert grey.scope2_kg + sg.scope2_kg == pytest.approx(summary.scope2_kg)
    assert grey.good_t + sg.good_t == pytest.approx(summary.good_t)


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
