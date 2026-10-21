"""Ambient temperature at the plant from January to April (simulated)."""

import math

import numpy as np
import numpy.typing as npt

from urjanetra.sim.heats import MINUTES_PER_DAY
from urjanetra.sim.rng import Stream, rng_for

# The seasonal rise matters: pump and compressor energy grow with temperature, so the
# baseline model needs a temperature term to avoid crediting or blaming the weather.
FIRST_DAY_MEAN_C = 22.0
LAST_DAY_MEAN_C = 31.0
LAST_DAY = 112
DAILY_SWING_C = 5.0
PEAK_MINUTE = 15 * 60
DAY_TO_DAY_SD_C = 0.8


def ambient_c(day: int, seed: int) -> npt.NDArray[np.float64]:
    """Ambient temperature in °C for each minute of a simulated day."""
    seasonal = FIRST_DAY_MEAN_C + (LAST_DAY_MEAN_C - FIRST_DAY_MEAN_C) * (day - 1) / (LAST_DAY - 1)
    day_offset = float(rng_for(seed, day, Stream.WEATHER).normal(0.0, DAY_TO_DAY_SD_C))
    minutes = np.arange(MINUTES_PER_DAY)
    daily_cycle = DAILY_SWING_C * np.cos(2 * math.pi * (minutes - PEAK_MINUTE) / MINUTES_PER_DAY)
    return seasonal + day_offset + daily_cycle
