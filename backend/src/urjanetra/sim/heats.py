"""Furnace heats: splitting a day's tonnes into heats, and the plant's habitual schedule."""

import math
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from urjanetra.domain.config import Alloy, PlantConfig
from urjanetra.domain.time import day_start_ts
from urjanetra.sim.production import DayProductionPlan

MINUTES_PER_DAY = 24 * 60
# Relative spread of individual charges around the day's average charge.
CHARGE_SPREAD = 0.03
HABIT_FIRST_START_MIN = 30
# Leaves room for the longest heat cycle (melting, holding and tapping) before midnight.
HABIT_LAST_START_MARGIN_MIN = 100


@dataclass(frozen=True)
class FurnacePractice:
    hold_mean_min: float
    lid_open_fraction: float
    charge_mean_t: float
    melt_energy_factor: float


BASELINE_PRACTICE = FurnacePractice(
    hold_mean_min=30.0, lid_open_fraction=0.50, charge_mean_t=0.92, melt_energy_factor=1.00
)


@dataclass(frozen=True)
class HeatSpec:
    heat_no: int
    alloy: Alloy
    charge_t: float


@dataclass(frozen=True)
class ScheduledHeat:
    spec: HeatSpec
    furnace: str
    start_ts: int


def split_into_heats(
    plan: DayProductionPlan,
    practice: FurnacePractice,
    plant: PlantConfig,
    rng: np.random.Generator,
) -> list[HeatSpec]:
    if plan.planned_t <= 0:
        return []

    capacity_t = min(furnace.capacity_t for furnace in plant.furnaces)
    count = _heat_count(plan.planned_t, practice.charge_mean_t, capacity_t)
    charges = _charges(plan.planned_t, count, capacity_t, rng)
    sg_positions = {
        int(position)
        for position in rng.choice(count, size=round(count * plan.sg_share), replace=False)
    }
    return [
        HeatSpec(
            heat_no=position + 1,
            alloy="sg" if position in sg_positions else "grey",
            charge_t=float(charge),
        )
        for position, charge in enumerate(charges)
    ]


def habit_schedule(heats: list[HeatSpec], day: int, plant: PlantConfig) -> list[ScheduledHeat]:
    """The plant's habit before any Time-of-Day planning: heats spread evenly over the day."""
    if not heats:
        return []

    first_start_ts = day_start_ts(day) + HABIT_FIRST_START_MIN * 60
    window_min = MINUTES_PER_DAY - HABIT_FIRST_START_MIN - HABIT_LAST_START_MARGIN_MIN
    gap_min = window_min // (len(heats) - 1) if len(heats) > 1 else 0
    furnace_codes = [furnace.code for furnace in plant.furnaces]
    return [
        ScheduledHeat(
            spec=heat,
            furnace=furnace_codes[position % len(furnace_codes)],
            start_ts=first_start_ts + position * gap_min * 60,
        )
        for position, heat in enumerate(heats)
    ]


def _heat_count(planned_t: float, charge_mean_t: float, capacity_t: float) -> int:
    by_practice = math.floor(planned_t / charge_mean_t + 0.5)
    # The crucible sets a floor: the day's metal must fit in heats of at most capacity_t.
    by_capacity = math.ceil(planned_t / capacity_t - 1e-9)
    return max(1, by_practice, by_capacity)


def _charges(
    planned_t: float, count: int, capacity_t: float, rng: np.random.Generator
) -> npt.NDArray[np.float64]:
    weights = np.clip(
        rng.normal(1.0, CHARGE_SPREAD, count), 1 - 3 * CHARGE_SPREAD, 1 + 3 * CHARGE_SPREAD
    )
    charges = planned_t * weights / weights.sum()
    # A charge above the crucible size hands its excess to heats that still have room.
    # The heat count guarantees there is enough room in total.
    over = charges > capacity_t
    if over.any():
        excess = float((charges[over] - capacity_t).sum())
        charges = np.minimum(charges, capacity_t)
        room = capacity_t - charges
        charges = charges + excess * room / room.sum()
    # Guards against float rounding pushing a full charge a hair above capacity.
    return np.minimum(charges, capacity_t)
