"""Induction furnace heats: energy per heat and 1-minute power profiles."""

import math
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from urjanetra.domain.config import Alloy, FurnaceConfig, PlantConfig
from urjanetra.domain.melting import (
    SCRAP_ENERGY_FACTOR,
    SCRAP_SHARE,
    SUPERHEAT_KWH_PER_T_C,
    ScrapGrade,
)
from urjanetra.domain.time import day_index, day_start_ts
from urjanetra.sim.heats import MINUTES_PER_DAY, FurnacePractice, ScheduledHeat

HOLD_TIME_CV = 0.35
# The share of holding time with the lid open varies by up to 20% from heat to heat.
LID_OPEN_JITTER = 0.2
# SG iron is tapped hotter than grey iron. Operators tap about 20 °C above each alloy's target
# (domain/melting.py), and plant.yaml's melting energy per tonne includes that habit.
TAP_TEMPERATURE_C: dict[Alloy, float] = {"grey": 1480.0, "sg": 1520.0}
TAP_TEMPERATURE_SD_C = 10.0


@dataclass(frozen=True)
class HeatResult:
    heat_id: str
    furnace: str
    alloy: Alloy
    charge_t: float
    start_ts: int
    melt_min: int
    hold_min: int
    lid_open_min: int
    tap_ts: int
    kwh: float
    tap_temp_c: float
    scrap_grade: ScrapGrade


def run_heat(
    heat: ScheduledHeat,
    practice: FurnacePractice,
    plant: PlantConfig,
    rng: np.random.Generator,
    scrap_rng: np.random.Generator,
) -> HeatResult:
    furnace = _furnace(plant, heat.furnace)
    spec = heat.spec
    hold_min = max(1, round(_lognormal(rng, practice.hold_mean_min, HOLD_TIME_CV)))
    lid_share = practice.lid_open_fraction * rng.uniform(1 - LID_OPEN_JITTER, 1 + LID_OPEN_JITTER)
    lid_open_min = min(hold_min, round(hold_min * lid_share))
    tap_temp_c = float(rng.normal(TAP_TEMPERATURE_C[spec.alloy], TAP_TEMPERATURE_SD_C))
    scrap_grade = _scrap_grade(scrap_rng)
    # The configured energy per tonne holds for the usual tap temperature and scrap mix; a heat
    # tapped hotter, or melted from rustier scrap, needs more.
    extra_heat_kwh = (tap_temp_c - TAP_TEMPERATURE_C[spec.alloy]) * SUPERHEAT_KWH_PER_T_C
    melt_kwh = (
        spec.charge_t
        * (
            plant.melting_energy_kwh_per_t[spec.alloy]
            * practice.melt_energy_factor
            * SCRAP_ENERGY_FACTOR[scrap_grade]
            + extra_heat_kwh
        )
        + furnace.fixed_loss_kwh
    )
    melt_min = max(1, round(melt_kwh / furnace.rated_kw * 60))
    profile = _profile(melt_min, hold_min, lid_open_min, furnace)

    return HeatResult(
        heat_id=f"D{day_index(heat.start_ts):03d}-H{spec.heat_no:02d}",
        furnace=heat.furnace,
        alloy=spec.alloy,
        charge_t=spec.charge_t,
        start_ts=heat.start_ts,
        melt_min=melt_min,
        hold_min=hold_min,
        lid_open_min=lid_open_min,
        tap_ts=heat.start_ts + (melt_min + hold_min) * 60,
        kwh=float(profile.sum()) / 60,
        tap_temp_c=tap_temp_c,
        scrap_grade=scrap_grade,
    )


def heat_profile(result: HeatResult, furnace: FurnaceConfig) -> npt.NDArray[np.float64]:
    """Power in kW for each minute of a heat, from the start of melting to tapping."""
    return _profile(result.melt_min, result.hold_min, result.lid_open_min, furnace)


def furnace_minutes(
    results: list[HeatResult], day: int, plant: PlantConfig
) -> dict[str, npt.NDArray[np.float64]]:
    """Power in kW for each furnace and each minute of one plant day (1,440 values).

    Include the previous day's heats: a heat that runs past midnight puts its last
    minutes into the next day.
    """
    day_start = day_start_ts(day)
    minutes = {furnace.code: np.zeros(MINUTES_PER_DAY) for furnace in plant.furnaces}
    for result in results:
        profile = heat_profile(result, _furnace(plant, result.furnace))
        offset = (result.start_ts - day_start) // 60
        first = max(offset, 0)
        last = min(offset + len(profile), MINUTES_PER_DAY)
        if first < last:
            minutes[result.furnace][first:last] += profile[first - offset : last - offset]
    return minutes


def _profile(
    melt_min: int, hold_min: int, lid_open_min: int, furnace: FurnaceConfig
) -> npt.NDArray[np.float64]:
    melting = np.full(melt_min, furnace.rated_kw)
    holding = np.full(hold_min, furnace.holding_kw)
    # The lid is open at the start of holding, while the melt is sampled and corrected.
    holding[:lid_open_min] += furnace.lid_extra_kw
    return np.concatenate([melting, holding])


def _scrap_grade(rng: np.random.Generator) -> ScrapGrade:
    grades = list(SCRAP_SHARE)
    return grades[int(rng.choice(len(grades), p=[SCRAP_SHARE[grade] for grade in grades]))]


def _lognormal(rng: np.random.Generator, mean: float, cv: float) -> float:
    sigma = math.sqrt(math.log(1 + cv**2))
    mu = math.log(mean) - sigma**2 / 2
    return float(rng.lognormal(mu, sigma))


def _furnace(plant: PlantConfig, code: str) -> FurnaceConfig:
    for furnace in plant.furnaces:
        if furnace.code == code:
            return furnace
    raise ValueError(
        f"unknown furnace {code!r}; plant.yaml defines {[f.code for f in plant.furnaces]}"
    )
