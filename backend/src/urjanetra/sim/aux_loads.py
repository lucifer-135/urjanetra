"""Auxiliary loads: compressed air, sand plant, fettling, cooling pumps, lighting and misc.

Each everyday loss (PRD.md section 7.3) is an explicit part of a load that an AuxBehaviour
switch removes, so the simulator knows the true size of every saving.
"""

import math
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from urjanetra.domain.config import PlantConfig
from urjanetra.domain.time import is_working_day, minutes_since_midnight
from urjanetra.sim.heats import MINUTES_PER_DAY
from urjanetra.sim.rng import Stream, rng_for
from urjanetra.sim.weather import ambient_c

FloatArray = npt.NDArray[np.float64]
BoolArray = npt.NDArray[np.bool_]

# Load parameters, tuned so a baseline month matches the deck's auxiliary energy and the
# improved behaviours give the deck's savings (PRD.md sections 7.2 and 7.3).
AIR_DEMAND_KW = 17.7
AIR_UNLOADED_KW = 13.6
AIR_GROWTH_PER_DEG_ABOVE_25 = 0.003
SAND_LOADED_KW = 34.0
SAND_IDLE_KW = 15.0
SAND_BATCH_MIN = 12
SAND_GAP_MIN = (4, 30)
FETT_LOADED_KW = 25.0
FETT_IDLE_KW = 8.0
IDLE_SWITCH_OFF_AFTER_MIN = 10
PUMP_KW = 13.4
PUMP_GROWTH_PER_DEG_ABOVE_25 = 0.005
PUMP_STANDBY_AFTER_MIN = 23
LIGHTING_KW = 5.5
# Skylights cover half the shed, so only half of the lighting can go off in daylight.
DAYLIGHT_SWITCHABLE_SHARE = 0.5
DAYLIGHT_MINUTES = (9 * 60, 16 * 60)
OTHER_MISC_KW = 2.3
DAY_SHIFTS_MINUTES = (6 * 60, 22 * 60)
SHIFT_A_MINUTES = (6 * 60, 14 * 60)


@dataclass(frozen=True)
class AuxBehaviour:
    leak_fraction: float = 0.30
    compressor_on_in_breaks: bool = True
    compressor_on_sunday_prob: float = 0.5
    motor_idle_running: bool = True
    pumps_follow_furnace: bool = False
    daylight_lights_on: bool = True
    extra_air_leak_kw: float = 0.0
    pump_wear_factor: float = 1.0
    sand_left_running: bool = False
    extra_fettling_shift: bool = False


def aux_minutes(
    day: int,
    furnace_on: BoolArray,
    behaviour: AuxBehaviour,
    plant: PlantConfig,
    seed: int,
) -> dict[str, FloatArray]:
    """Power in kW for each auxiliary channel and each minute of one plant day."""
    working = is_working_day(day)
    ambient = ambient_c(day, seed)
    breaks = _break_mask(plant)
    # Batches are drawn on every day, whatever the behaviour, so the random stream never shifts.
    batches = _sand_batches(rng_for(seed, day, Stream.AUX_LOADS))
    return {
        "AIR": _compressor(day, working, breaks, ambient, behaviour),
        "SAND": _sand_plant(working, breaks, batches, behaviour),
        "FETT": _fettling(working, breaks, behaviour),
        "PUMP": _cooling_pumps(furnace_on, ambient, behaviour),
        "MISC": _lighting_and_misc(working, behaviour),
    }


def _compressor(
    day: int, working: bool, breaks: BoolArray, ambient: FloatArray, behaviour: AuxBehaviour
) -> FloatArray:
    leak_kw = behaviour.leak_fraction * AIR_DEMAND_KW + behaviour.extra_air_leak_kw
    if working:
        power = np.full(MINUTES_PER_DAY, AIR_DEMAND_KW + leak_kw)
        power[breaks] = AIR_UNLOADED_KW + leak_kw if behaviour.compressor_on_in_breaks else 0.0
    elif _left_on_this_sunday(day, behaviour.compressor_on_sunday_prob):
        power = np.full(MINUTES_PER_DAY, AIR_UNLOADED_KW + leak_kw)
    else:
        power = np.zeros(MINUTES_PER_DAY)
    return power * _ambient_factor(ambient, AIR_GROWTH_PER_DEG_ABOVE_25)


def _left_on_this_sunday(day: int, share: float) -> bool:
    # The share is spread evenly over the Sundays (the 1st, 3rd, ... for 0.5) instead of drawn
    # at random, so every month has the same count and the story's day-7 alarm always happens.
    sunday_number = day // 7
    return math.ceil(sunday_number * share - 1e-9) > math.ceil((sunday_number - 1) * share - 1e-9)


def _sand_batches(rng: np.random.Generator) -> BoolArray:
    """Minutes in which the sand plant mixes a batch; the minutes between are waiting time."""
    loaded = np.zeros(MINUTES_PER_DAY, dtype=bool)
    minute = 0
    while minute < MINUTES_PER_DAY:
        loaded[minute : minute + SAND_BATCH_MIN] = True
        minute += SAND_BATCH_MIN + int(rng.integers(SAND_GAP_MIN[0], SAND_GAP_MIN[1] + 1))
    return loaded


def _sand_plant(
    working: bool, breaks: BoolArray, batches: BoolArray, behaviour: AuxBehaviour
) -> FloatArray:
    if not working:
        if behaviour.sand_left_running:
            return np.full(MINUTES_PER_DAY, SAND_IDLE_KW)
        return np.zeros(MINUTES_PER_DAY)
    active = np.ones(MINUTES_PER_DAY, dtype=bool)
    return _motor_power(
        batches & ~breaks,
        active,
        SAND_LOADED_KW,
        SAND_IDLE_KW,
        behaviour.motor_idle_running,
    )


def _fettling(working: bool, breaks: BoolArray, behaviour: AuxBehaviour) -> FloatArray:
    if working:
        active = _minute_window(*DAY_SHIFTS_MINUTES)
    elif behaviour.extra_fettling_shift:
        active = _minute_window(*SHIFT_A_MINUTES)
    else:
        return np.zeros(MINUTES_PER_DAY)
    return _motor_power(
        active & ~breaks,
        active,
        FETT_LOADED_KW,
        FETT_IDLE_KW,
        behaviour.motor_idle_running,
    )


def _motor_power(
    loaded: BoolArray,
    active: BoolArray,
    loaded_kw: float,
    idle_kw: float,
    idle_running: bool,
) -> FloatArray:
    """Loaded power while working, idle power while waiting inside active hours, else zero."""
    power = np.where(loaded, loaded_kw, np.where(active, idle_kw, 0.0))
    if idle_running:
        return power
    # The switch-off rule (action A7) stops a motor once it has idled for a few minutes.
    idle_for = 0
    for minute in range(MINUTES_PER_DAY):
        idle_for = idle_for + 1 if active[minute] and not loaded[minute] else 0
        if idle_for > IDLE_SWITCH_OFF_AFTER_MIN:
            power[minute] = 0.0
    return power


def _cooling_pumps(
    furnace_on: BoolArray, ambient: FloatArray, behaviour: AuxBehaviour
) -> FloatArray:
    power = np.full(MINUTES_PER_DAY, PUMP_KW)
    if behaviour.pumps_follow_furnace:
        # One of the two pumps stops once both furnaces have been off for a while. One pump
        # always keeps running: the coils must never be left without cooling.
        off_for = 0
        for minute in range(MINUTES_PER_DAY):
            off_for = 0 if furnace_on[minute] else off_for + 1
            if off_for > PUMP_STANDBY_AFTER_MIN:
                power[minute] = PUMP_KW / 2
    growth = _ambient_factor(ambient, PUMP_GROWTH_PER_DEG_ABOVE_25)
    return power * behaviour.pump_wear_factor * growth


def _lighting_and_misc(working: bool, behaviour: AuxBehaviour) -> FloatArray:
    lighting = np.full(MINUTES_PER_DAY, LIGHTING_KW)
    if not behaviour.daylight_lights_on:
        lighting[_minute_window(*DAYLIGHT_MINUTES)] *= 1 - DAYLIGHT_SWITCHABLE_SHARE
    other_kw = OTHER_MISC_KW if working else 0.0
    return lighting + other_kw


def _break_mask(plant: PlantConfig) -> BoolArray:
    mask = np.zeros(MINUTES_PER_DAY, dtype=bool)
    for brk in plant.breaks:
        start = minutes_since_midnight(brk.start)
        mask[start : start + brk.minutes] = True
    return mask


def _minute_window(start: int, end: int) -> BoolArray:
    minutes = np.arange(MINUTES_PER_DAY)
    return np.asarray((minutes >= start) & (minutes < end))


def _ambient_factor(ambient: FloatArray, growth_per_deg: float) -> FloatArray:
    return 1 + growth_per_deg * np.clip(ambient - 25.0, 0.0, None)
