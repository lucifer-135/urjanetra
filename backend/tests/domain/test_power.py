import math

import pytest

from urjanetra.domain.config import load_plant_config
from urjanetra.domain.power import (
    apparent_kva,
    power_factor,
    projected_block_kva,
    reactive_kvar,
)


def test_reactive_power_follows_the_power_factor() -> None:
    assert reactive_kvar(100.0, 1.0) == pytest.approx(0.0)
    assert reactive_kvar(80.0, 0.8) == pytest.approx(60.0)


def test_power_factor_of_energy_totals() -> None:
    assert power_factor(80.0, 60.0) == pytest.approx(0.8)
    # With no energy at all there is nothing to correct.
    assert power_factor(0.0, 0.0) == 1.0


def test_apparent_power() -> None:
    assert apparent_kva(80.0, 60.0) == pytest.approx(100.0)


def test_a_block_is_projected_from_its_minutes_so_far() -> None:
    # Five minutes at 900 kVA, then the latest minute (1,200 kVA) held for the other nine.
    minutes = [900.0] * 5 + [1200.0]
    assert projected_block_kva(minutes) == pytest.approx((5 * 900 + 10 * 1200) / 15)
    assert projected_block_kva([1000.0] * 15) == pytest.approx(1000.0)


def test_a_block_needs_at_least_one_minute() -> None:
    with pytest.raises(ValueError):
        projected_block_kva([])


def test_every_load_group_has_a_power_factor() -> None:
    power = load_plant_config().power
    groups = {channel.group for channel in load_plant_config().channels} - {"incomer"}

    assert set(power.natural_power_factor) == groups
    assert all(0 < pf <= 1 for pf in power.natural_power_factor.values())
    assert power.alert_power_factor < power.apfc_target_power_factor <= 1
    assert math.isfinite(power.max_demand_target_kva)
