"""Wireless motor tags: vibration and bearing temperature every 10 minutes."""

import math

import numpy as np
import numpy.typing as npt

from urjanetra.domain.batch import MotorReading
from urjanetra.domain.config import PlantConfig
from urjanetra.domain.time import day_start_ts
from urjanetra.sim.aux_loads import AIR_DEMAND_KW, PUMP_KW, SAND_LOADED_KW
from urjanetra.sim.rng import Stream, rng_for

TAG_INTERVAL_MIN = 10
TAGS_PER_DAY = 24 * 60 // TAG_INTERVAL_MIN
HEALTHY_VIB_MM_S = 1.5
VIB_NOISE = 0.08
# A stopped motor still picks up some vibration from the machines around it.
BACKGROUND_VIB_MM_S = 0.2
RUNNING_KW = 2.0
TEMP_RISE_AT_REFERENCE_C = 25.0
WEAR_TEMP_RISE_C = 8.0
TEMP_NOISE_C = 0.5
WEAR_GROWTH_PER_DAY = 0.12
# Power at which each motor reaches its normal running temperature rise.
REFERENCE_KW = {"AIR": AIR_DEMAND_KW, "SAND": SAND_LOADED_KW, "PUMP": PUMP_KW}


def motor_tags(
    day: int,
    aux: dict[str, npt.NDArray[np.float64]],
    wear: dict[str, float],
    ambient: npt.NDArray[np.float64],
    plant: PlantConfig,
    seed: int,
) -> list[MotorReading]:
    """10-minute readings for every motor in the plant config over one plant day."""
    rng = rng_for(seed, day, Stream.MOTOR_TAGS)
    start_ts = day_start_ts(day)
    # Noise is drawn for every slot of every motor, running or not, so the stream never shifts.
    vib_noise = rng.normal(1.0, VIB_NOISE, size=(len(plant.motors), TAGS_PER_DAY))
    temp_noise = rng.normal(0.0, TEMP_NOISE_C, size=(len(plant.motors), TAGS_PER_DAY))
    ambient_by_slot = ambient.reshape(TAGS_PER_DAY, TAG_INTERVAL_MIN).mean(axis=1)
    readings: list[MotorReading] = []
    for index, motor in enumerate(plant.motors):
        kw = aux[motor.channel].reshape(TAGS_PER_DAY, TAG_INTERVAL_MIN).mean(axis=1)
        wear_level = wear.get(motor.id, 0.0)
        running = kw > RUNNING_KW
        vib = np.where(
            running,
            HEALTHY_VIB_MM_S * (1 + wear_level) * vib_noise[index],
            BACKGROUND_VIB_MM_S * vib_noise[index],
        )
        rise = TEMP_RISE_AT_REFERENCE_C * kw / REFERENCE_KW[motor.channel]
        temp = ambient_by_slot + np.where(running, rise + WEAR_TEMP_RISE_C * wear_level, 0.0)
        temp = temp + temp_noise[index]
        readings.extend(
            MotorReading(
                motor_id=motor.id,
                ts=start_ts + slot * TAG_INTERVAL_MIN * 60,
                vib_mm_s=round(float(vib[slot]), 3),
                temp_c=round(float(temp[slot]), 2),
            )
            for slot in range(TAGS_PER_DAY)
        )
    return readings


def bearing_wear(day: int, onset_day: int, alarm_day: int, alarm_mm_s: float) -> float:
    """Extra vibration, as a multiple of healthy vibration, of a bearing wearing since onset_day.

    Wear grows exponentially and is scaled so that vibration reaches alarm_mm_s on alarm_day.
    """
    if day < onset_day:
        return 0.0
    wear_at_alarm = alarm_mm_s / HEALTHY_VIB_MM_S - 1
    scale = wear_at_alarm / (math.exp(WEAR_GROWTH_PER_DAY * (alarm_day - onset_day)) - 1)
    return scale * (math.exp(WEAR_GROWTH_PER_DAY * (day - onset_day)) - 1)
