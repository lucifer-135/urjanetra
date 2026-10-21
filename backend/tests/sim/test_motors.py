from collections.abc import Callable

import numpy as np
import numpy.typing as npt

from urjanetra.domain.batch import MotorReading
from urjanetra.domain.config import load_plant_config
from urjanetra.domain.time import is_working_day
from urjanetra.sim.aux_loads import AuxBehaviour, aux_minutes
from urjanetra.sim.motors import bearing_wear, motor_tags
from urjanetra.sim.weather import ambient_c

SEED = 42
RUNNING_VIB_MM_S = 0.5
FurnaceOn = Callable[[int], npt.NDArray[np.bool_]]


def tags_for(day: int, wear: dict[str, float], furnace_on: FurnaceOn) -> list[MotorReading]:
    plant = load_plant_config()
    aux = aux_minutes(day, furnace_on(day), AuxBehaviour(), plant, SEED)
    return motor_tags(day, aux, wear, ambient_c(day, SEED), plant, SEED)


def running_vibration(readings: list[MotorReading], motor_id: str) -> list[float]:
    return [
        reading.vib_mm_s
        for reading in readings
        if reading.motor_id == motor_id and reading.vib_mm_s > RUNNING_VIB_MM_S
    ]


def test_motor_tags_every_ten_minutes(furnace_on: FurnaceOn) -> None:
    readings = tags_for(1, {}, furnace_on)

    for motor_id in ("M-AIR", "M-SAND", "M-PUMP"):
        times = [reading.ts for reading in readings if reading.motor_id == motor_id]
        assert len(times) == 144
        assert set(np.diff(times)) == {600}


def test_motor_tags_healthy(furnace_on: FurnaceOn) -> None:
    vibration = [
        value
        for day in range(1, 29)
        for value in running_vibration(tags_for(day, {}, furnace_on), "M-SAND")
    ]
    median = float(np.median(vibration))
    scaled_mad = 1.4826 * float(np.median(np.abs(np.array(vibration) - median)))

    assert 1.3 <= median <= 1.7
    assert scaled_mad < 0.25


def test_wear_curve(furnace_on: FurnaceOn) -> None:
    first_alarm_day = None
    for day in range(55, 100):
        if not is_working_day(day):
            continue
        wear = {"M-SAND": bearing_wear(day, onset_day=55, alarm_day=80, alarm_mm_s=4.5)}
        if np.median(running_vibration(tags_for(day, wear, furnace_on), "M-SAND")) >= 4.5:
            first_alarm_day = day
            break

    assert first_alarm_day is not None
    assert abs(first_alarm_day - 80) <= 2


def test_no_wear_before_onset() -> None:
    assert bearing_wear(54, onset_day=55, alarm_day=80, alarm_mm_s=4.5) == 0.0
