import pytest

from urjanetra.analytics.upgrades import (
    SolarSlot,
    retrofit_option,
    simulate_solar,
    solar_kw_per_kwp,
)
from urjanetra.domain.config import load_upgrade_config

SLOT_H = 0.25
DAY_SLOTS = 96


def _day(load_kw: float, prices: dict[str, float] | None = None) -> list[SolarSlot]:
    """One day of constant load, with the model plant's tariff hours."""
    prices = prices or {"peak": 9.0, "solar": 6.0, "normal": 7.5}
    slots = []
    for slot in range(DAY_SLOTS):
        minute = slot * 15
        kind = (
            "peak"
            if 360 <= minute < 540 or 1080 <= minute < 1320
            else "solar"
            if 540 <= minute < 1020
            else "normal"
        )
        slots.append(SolarSlot(minute, load_kw, kind, prices[kind]))
    return slots


def test_an_average_day_of_sun_gives_the_configured_energy() -> None:
    config = load_upgrade_config()

    energy = sum(solar_kw_per_kwp(slot * 15, config.solar) * SLOT_H for slot in range(DAY_SLOTS))

    assert energy == pytest.approx(config.solar.kwh_per_kwp_per_day, rel=1e-3)
    assert solar_kw_per_kwp(5 * 60, config.solar) == 0.0
    assert solar_kw_per_kwp(19 * 60, config.solar) == 0.0


def test_nothing_installed_changes_nothing() -> None:
    result = simulate_solar(_day(500.0), kwp=0.0, battery_kwh=0.0, config=load_upgrade_config())

    assert result.grid_kwh_after == pytest.approx(result.grid_kwh_before)
    assert result.cost_inr_after == pytest.approx(result.cost_inr_before)


def test_solar_below_the_load_is_all_used() -> None:
    config = load_upgrade_config()

    result = simulate_solar(_day(500.0), kwp=100.0, battery_kwh=0.0, config=config)

    assert result.solar_kwh == pytest.approx(450.0, rel=1e-3)
    assert result.solar_used_kwh == pytest.approx(result.solar_kwh)
    assert result.grid_kwh_after == pytest.approx(result.grid_kwh_before - 450.0, rel=1e-3)
    assert result.cost_inr_after < result.cost_inr_before


def test_solar_above_the_load_is_spilled_without_a_battery() -> None:
    result = simulate_solar(_day(20.0), kwp=100.0, battery_kwh=0.0, config=load_upgrade_config())

    assert result.solar_used_kwh < result.solar_kwh
    assert result.grid_kwh_after >= 0.0


def test_a_battery_moves_cheap_energy_into_peak_hours() -> None:
    config = load_upgrade_config()

    without = simulate_solar(_day(500.0), kwp=0.0, battery_kwh=0.0, config=config)
    result = simulate_solar(_day(500.0), kwp=0.0, battery_kwh=200.0, config=config)

    # Charged in cheap solar hours, discharged in peak hours: less peak energy, lower bill.
    assert result.peak_kwh_after < without.peak_kwh_after
    assert result.battery_discharged_kwh > 0
    assert result.cost_inr_after < without.cost_inr_after
    # Charging losses mean the plant buys a little more energy in all.
    assert result.grid_kwh_after > without.grid_kwh_after


def test_a_retrofit_pays_back_from_its_share_of_the_measured_energy() -> None:
    config = load_upgrade_config()
    compressor = next(spec for spec in config.retrofits if spec.code == "U1")

    option = retrofit_option(compressor, kwh=10_000.0, energy_cost_inr=75_000.0, days=28)

    assert option.measured_kwh_per_year == pytest.approx(10_000.0 * 365 / 28)
    assert option.saving_kwh_per_year == pytest.approx(0.20 * 10_000.0 * 365 / 28)
    # At ₹7.50 per kWh, the measured price of the group's energy.
    assert option.saving_inr_per_year == pytest.approx(7.5 * option.saving_kwh_per_year)
    assert option.payback_years == pytest.approx(250_000 / option.saving_inr_per_year)
