import math
from dataclasses import replace
from itertools import pairwise

import pytest

from urjanetra.domain.config import load_plant_config
from urjanetra.domain.time import day_start_ts
from urjanetra.sim.heats import (
    BASELINE_PRACTICE,
    FurnacePractice,
    HeatSpec,
    habit_schedule,
    split_into_heats,
)
from urjanetra.sim.production import DayProductionPlan, plan_day
from urjanetra.sim.rng import Stream, rng_for

SEED = 42
FULL_HEAT_PRACTICE = replace(BASELINE_PRACTICE, charge_mean_t=0.98)


def heats_by_day(
    days: range, practice: FurnacePractice
) -> list[tuple[DayProductionPlan, list[HeatSpec]]]:
    plant = load_plant_config()
    result = []
    for day in days:
        plan = plan_day(day, plant, SEED)
        heats = split_into_heats(plan, practice, plant, rng_for(SEED, day, Stream.HEAT_PRACTICE))
        result.append((plan, heats))
    return result


def test_split_heats_matches_plan() -> None:
    for plan, heats in heats_by_day(range(1, 29), BASELINE_PRACTICE):
        assert sum(heat.charge_t for heat in heats) == pytest.approx(plan.planned_t, abs=1e-9)
        assert all(heat.charge_t <= 1.0 for heat in heats)
        assert [heat.heat_no for heat in heats] == list(range(1, len(heats) + 1))


def test_sunday_has_no_heats() -> None:
    [(plan, heats)] = heats_by_day(range(7, 8), BASELINE_PRACTICE)

    assert plan.working is False
    assert heats == []


def mean_charge(practice: FurnacePractice) -> float:
    all_heats = [heat for _, heats in heats_by_day(range(1, 29), practice) for heat in heats]
    return sum(heat.charge_t for heat in all_heats) / len(all_heats)


def test_baseline_mean_charge() -> None:
    assert mean_charge(BASELINE_PRACTICE) == pytest.approx(0.92, abs=0.02)


def test_full_heats_use_fewest_heats() -> None:
    # With whole heats, a 1.0 t crucible and each day's tonnes met exactly, the fewest heats
    # per day is the best possible: about 0.95 t per heat on average, not 0.98.
    for plan, heats in heats_by_day(range(1, 29), FULL_HEAT_PRACTICE):
        assert len(heats) == math.ceil(plan.planned_t - 1e-9)

    assert mean_charge(FULL_HEAT_PRACTICE) >= mean_charge(BASELINE_PRACTICE) + 0.02


def test_habit_schedule() -> None:
    plant = load_plant_config()
    [(_, heats)] = heats_by_day(range(1, 2), BASELINE_PRACTICE)

    schedule = habit_schedule(heats, 1, plant)
    starts = [heat.start_ts for heat in schedule]
    gaps = {later - earlier for earlier, later in pairwise(starts)}

    assert [heat.spec for heat in schedule] == heats
    assert starts[0] == day_start_ts(1) + 30 * 60
    assert len(gaps) == 1
    assert [heat.furnace for heat in schedule] == ["F1", "F2"] * (len(heats) // 2) + (
        ["F1"] if len(heats) % 2 else []
    )
    assert starts[-1] <= day_start_ts(2) - 100 * 60
