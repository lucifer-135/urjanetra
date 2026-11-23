from collections.abc import Callable

import numpy as np
import numpy.typing as npt
import pytest

from urjanetra.domain.config import load_plant_config
from urjanetra.sim.furnace import HeatResult, furnace_minutes, run_heat
from urjanetra.sim.heats import BASELINE_PRACTICE, habit_schedule, split_into_heats
from urjanetra.sim.production import plan_day
from urjanetra.sim.rng import Stream, rng_for

SEED = 42

FurnaceOn = Callable[[int], npt.NDArray[np.bool_]]


@pytest.fixture(scope="session")
def furnace_on() -> FurnaceOn:
    """Minutes of a day when any furnace draws power, under the baseline habit schedule."""
    plant = load_plant_config()
    heats_by_day: dict[int, list[HeatResult]] = {}

    def heats(day: int) -> list[HeatResult]:
        if day not in heats_by_day:
            rng = rng_for(SEED, day, Stream.HEAT_PRACTICE)
            specs = split_into_heats(plan_day(day, plant, SEED), BASELINE_PRACTICE, plant, rng)
            schedule = habit_schedule(specs, day, plant)
            scrap_rng = rng_for(SEED, day, Stream.SCRAP)
            heats_by_day[day] = [
                run_heat(heat, BASELINE_PRACTICE, plant, rng, scrap_rng) for heat in schedule
            ]
        return heats_by_day[day]

    def on(day: int) -> npt.NDArray[np.bool_]:
        results = heats(day - 1) + heats(day) if day > 1 else heats(day)
        minutes = furnace_minutes(results, day, plant)
        return np.asarray(sum(minutes.values()) > 0)

    return on
