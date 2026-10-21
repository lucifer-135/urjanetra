from collections.abc import Callable

import numpy as np
import numpy.typing as npt
import pytest

from urjanetra.domain.config import load_plant_config
from urjanetra.sim.aux_loads import AuxBehaviour, aux_minutes

SEED = 42
MONTH = range(1, 29)
IMPROVED = AuxBehaviour(
    leak_fraction=0.10,
    compressor_on_in_breaks=False,
    compressor_on_sunday_prob=0.0,
    motor_idle_running=False,
    pumps_follow_furnace=True,
    daylight_lights_on=False,
)
FurnaceOn = Callable[[int], npt.NDArray[np.bool_]]


def monthly_kwh(behaviour: AuxBehaviour, furnace_on: FurnaceOn) -> dict[str, float]:
    plant = load_plant_config()
    totals = {"AIR": 0.0, "SAND_FETT": 0.0, "PUMP": 0.0, "MISC": 0.0}
    for day in MONTH:
        minutes = aux_minutes(day, furnace_on(day), behaviour, plant, SEED)
        totals["AIR"] += minutes["AIR"].sum() / 60
        totals["SAND_FETT"] += (minutes["SAND"].sum() + minutes["FETT"].sum()) / 60
        totals["PUMP"] += minutes["PUMP"].sum() / 60
        totals["MISC"] += minutes["MISC"].sum() / 60
    return totals


def test_aux_baseline_calibration(furnace_on: FurnaceOn) -> None:
    baseline = monthly_kwh(AuxBehaviour(), furnace_on)

    assert baseline["AIR"] == pytest.approx(14_000, rel=0.05)
    assert baseline["SAND_FETT"] == pytest.approx(22_000, rel=0.05)
    assert baseline["PUMP"] == pytest.approx(9_000, rel=0.05)
    assert baseline["MISC"] == pytest.approx(5_000, rel=0.05)


def test_aux_improved(furnace_on: FurnaceOn) -> None:
    baseline = monthly_kwh(AuxBehaviour(), furnace_on)
    improved = monthly_kwh(IMPROVED, furnace_on)
    change = {group: improved[group] / baseline[group] - 1 for group in baseline}

    assert change["AIR"] == pytest.approx(-0.25, abs=0.03)
    assert change["SAND_FETT"] == pytest.approx(-0.12, abs=0.03)
    assert change["PUMP"] == pytest.approx(-0.15, abs=0.03)
    assert change["MISC"] == pytest.approx(-0.10, abs=0.03)


def test_compressor_left_on_half_the_sundays(furnace_on: FurnaceOn) -> None:
    plant = load_plant_config()
    air = {
        day: aux_minutes(day, furnace_on(day), AuxBehaviour(), plant, SEED)["AIR"]
        for day in (7, 14, 21, 28)
    }

    assert (air[7] > 0).all() and (air[21] > 0).all()
    assert (air[14] == 0).all() and (air[28] == 0).all()


def test_sand_left_running_on_sunday(furnace_on: FurnaceOn) -> None:
    plant = load_plant_config()

    usual = aux_minutes(49, furnace_on(49), AuxBehaviour(), plant, SEED)["SAND"]
    left_running = aux_minutes(
        49, furnace_on(49), AuxBehaviour(sand_left_running=True), plant, SEED
    )["SAND"]

    assert (usual == 0).all()
    assert (left_running > 0).all()


def test_extra_air_leak_adds_load_while_compressor_runs(furnace_on: FurnaceOn) -> None:
    plant = load_plant_config()

    usual = aux_minutes(38, furnace_on(38), AuxBehaviour(), plant, SEED)["AIR"]
    leaking = aux_minutes(38, furnace_on(38), AuxBehaviour(extra_air_leak_kw=8.0), plant, SEED)[
        "AIR"
    ]

    # Compressor power grows slightly with temperature above 25 °C, hence the tolerance.
    assert leaking - usual == pytest.approx(np.full(1440, 8.0), rel=0.03)


def test_extra_fettling_shift_runs_only_in_shift_a(furnace_on: FurnaceOn) -> None:
    plant = load_plant_config()

    fettling = aux_minutes(
        56, furnace_on(56), AuxBehaviour(extra_fettling_shift=True), plant, SEED
    )["FETT"]

    assert (fettling[6 * 60 : 14 * 60] > 0).all()
    assert (fettling[: 6 * 60] == 0).all() and (fettling[14 * 60 :] == 0).all()
