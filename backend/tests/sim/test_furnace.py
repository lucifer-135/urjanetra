from itertools import pairwise

import pytest

from urjanetra.domain.config import load_plant_config
from urjanetra.domain.melting import SCRAP_SHARE
from urjanetra.domain.time import day_start_ts
from urjanetra.sim.furnace import HeatResult, furnace_minutes, heat_profile, run_heat
from urjanetra.sim.heats import (
    BASELINE_PRACTICE,
    FurnacePractice,
    habit_schedule,
    split_into_heats,
)
from urjanetra.sim.production import plan_day
from urjanetra.sim.rng import Stream, rng_for

SEED = 42
IMPROVED_PRACTICE = FurnacePractice(
    hold_mean_min=15.0, lid_open_fraction=0.15, charge_mean_t=0.98, melt_energy_factor=0.98
)


def run_days(days: range, practice: FurnacePractice) -> list[list[HeatResult]]:
    plant = load_plant_config()
    by_day = []
    for day in days:
        rng = rng_for(SEED, day, Stream.HEAT_PRACTICE)
        scrap_rng = rng_for(SEED, day, Stream.SCRAP)
        heats = split_into_heats(plan_day(day, plant, SEED), practice, plant, rng)
        schedule = habit_schedule(heats, day, plant)
        by_day.append([run_heat(heat, practice, plant, rng, scrap_rng) for heat in schedule])
    return by_day


def furnace_sec(practice: FurnacePractice) -> float:
    results = [result for day in run_days(range(1, 29), practice) for result in day]
    return sum(result.kwh for result in results) / sum(result.charge_t for result in results)


def test_baseline_calibration() -> None:
    assert furnace_sec(BASELINE_PRACTICE) == pytest.approx(720, abs=15)


def test_improved_calibration() -> None:
    assert furnace_sec(IMPROVED_PRACTICE) == pytest.approx(655, abs=15)


def test_profile_matches_heat() -> None:
    plant = load_plant_config()
    furnaces = {furnace.code: furnace for furnace in plant.furnaces}

    for day in run_days(range(1, 8), BASELINE_PRACTICE):
        for result in day:
            profile = heat_profile(result, furnaces[result.furnace])
            assert len(profile) == result.melt_min + result.hold_min
            assert profile.sum() / 60 == pytest.approx(result.kwh, rel=0.005)


def test_no_overlap_on_furnace() -> None:
    for day in run_days(range(1, 29), BASELINE_PRACTICE):
        for code in ("F1", "F2"):
            heats = sorted((r for r in day if r.furnace == code), key=lambda r: r.start_ts)
            assert all(earlier.tap_ts <= later.start_ts for earlier, later in pairwise(heats))


def test_tap_temperature_by_alloy() -> None:
    results = [result for day in run_days(range(1, 29), BASELINE_PRACTICE) for result in day]
    grey = [result.tap_temp_c for result in results if result.alloy == "grey"]
    sg = [result.tap_temp_c for result in results if result.alloy == "sg"]

    assert sum(grey) / len(grey) == pytest.approx(1480, abs=5)
    assert sum(sg) / len(sg) == pytest.approx(1520, abs=5)


def test_scrap_grades_follow_the_usual_mix() -> None:
    results = [result for day in run_days(range(1, 29), BASELINE_PRACTICE) for result in day]

    for grade, share in SCRAP_SHARE.items():
        count = sum(result.scrap_grade == grade for result in results)
        assert count / len(results) == pytest.approx(share, abs=0.05)


def test_rusty_scrap_takes_longer_to_melt() -> None:
    results = [result for day in run_days(range(1, 29), BASELINE_PRACTICE) for result in day]

    def melt_min_per_t(grade: str) -> float:
        heats = [result for result in results if result.scrap_grade == grade]
        return sum(result.melt_min for result in heats) / sum(result.charge_t for result in heats)

    assert melt_min_per_t("rusty") > melt_min_per_t("clean") * 1.05


def test_hotter_taps_take_longer_to_melt() -> None:
    results = [result for day in run_days(range(1, 29), BASELINE_PRACTICE) for result in day]
    mixed_grey = [r for r in results if r.scrap_grade == "mixed" and r.alloy == "grey"]
    hot = [r for r in mixed_grey if r.tap_temp_c > 1490]
    cool = [r for r in mixed_grey if r.tap_temp_c < 1470]

    def melt_min_per_t(heats: list[HeatResult]) -> float:
        return sum(r.melt_min for r in heats) / sum(r.charge_t for r in heats)

    assert hot and cool
    assert melt_min_per_t(hot) > melt_min_per_t(cool)


def test_furnace_minutes_cover_the_day() -> None:
    plant = load_plant_config()
    [day_one] = run_days(range(1, 2), BASELINE_PRACTICE)

    minutes = furnace_minutes(day_one, 1, plant)

    assert set(minutes) == {"F1", "F2"}
    assert all(len(values) == 1440 for values in minutes.values())
    assert sum(values.sum() for values in minutes.values()) / 60 == pytest.approx(
        sum(result.kwh for result in day_one)
    )


def test_heat_past_midnight_spills_into_next_day() -> None:
    plant = load_plant_config()
    late_heat = HeatResult(
        heat_id="D001-H11",
        furnace="F1",
        alloy="grey",
        charge_t=1.0,
        start_ts=day_start_ts(2) - 30 * 60,
        melt_min=50,
        hold_min=20,
        lid_open_min=0,
        tap_ts=day_start_ts(2) + 40 * 60,
        kwh=0.0,
        tap_temp_c=1480.0,
        scrap_grade="mixed",
    )

    day1 = furnace_minutes([late_heat], 1, plant)["F1"]
    day2 = furnace_minutes([late_heat], 2, plant)["F1"]

    assert (day1 > 0).sum() == 30
    assert (day2 > 0).sum() == 40
