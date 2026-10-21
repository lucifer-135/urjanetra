"""Wireless motor tags: vibration and bearing temperature every 10 minutes."""

import math
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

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


@dataclass(frozen=True)
class MotorReading:
    motor_id: str
    ts: int
    vib_mm_s: float
    temp_c: float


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
    readings = []
    for motor in plant.motors:
        power = aux[motor.channel]
        wear_level = wear.get(motor.id, 0.0)
        for slot in range(TAGS_PER_DAY):
            window = slice(slot * TAG_INTERVAL_MIN, (slot + 1) * TAG_INTERVAL_MIN)
            kw = float(power[window].mean())
            ambient_now = float(ambient[window].mean())
            # Both noise terms are drawn for every reading so the stream never shifts.
            vib_noise = float(rng.normal(1.0, VIB_NOISE))
            temp_noise = float(rng.normal(0.0, TEMP_NOISE_C))
            if kw > RUNNING_KW:
                vib = HEALTHY_VIB_MM_S * (1 + wear_level) * vib_noise
                rise = TEMP_RISE_AT_REFERENCE_C * kw / REFERENCE_KW[motor.channel]
                temp = ambient_now + rise + WEAR_TEMP_RISE_C * wear_level + temp_noise
            else:
                vib = BACKGROUND_VIB_MM_S * vib_noise
                temp = ambient_now + temp_noise
            readings.append(
                MotorReading(
                    motor_id=motor.id,
                    ts=start_ts + slot * TAG_INTERVAL_MIN * 60,
                    vib_mm_s=round(vib, 3),
                    temp_c=round(temp, 2),
                )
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
