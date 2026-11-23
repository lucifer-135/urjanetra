import pytest

from urjanetra.domain.melting import (
    SCRAP_ENERGY_FACTOR,
    SCRAP_SHARE,
    SUPERHEAT_KWH_PER_T_C,
    superheat_kwh,
)


def test_superheat_is_the_energy_above_the_alloy_target() -> None:
    # Grey iron's target is 1,460 °C: 20 °C above it on 0.9 t.
    assert superheat_kwh(0.9, "grey", 1480.0) == pytest.approx(0.9 * 20 * SUPERHEAT_KWH_PER_T_C)
    # SG iron's target is 1,500 °C.
    assert superheat_kwh(1.0, "sg", 1510.0) == pytest.approx(10 * SUPERHEAT_KWH_PER_T_C)


def test_a_tap_at_or_below_target_has_no_superheat() -> None:
    assert superheat_kwh(1.0, "grey", 1460.0) == 0.0
    assert superheat_kwh(1.0, "grey", 1450.0) == 0.0


def test_scrap_grades_leave_the_average_melting_energy_unchanged() -> None:
    assert sum(SCRAP_SHARE.values()) == pytest.approx(1.0)
    average = sum(SCRAP_SHARE[grade] * SCRAP_ENERGY_FACTOR[grade] for grade in SCRAP_SHARE)
    assert average == pytest.approx(1.0, abs=0.001)
    assert (
        SCRAP_ENERGY_FACTOR["rusty"] > SCRAP_ENERGY_FACTOR["mixed"] > SCRAP_ENERGY_FACTOR["clean"]
    )
