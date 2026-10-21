import pytest

from urjanetra.domain.config import load_plant_config
from urjanetra.sim.production import DayProductionPlan, plan_day

SEED = 42


def plans(days: range) -> list[DayProductionPlan]:
    plant = load_plant_config()
    return [plan_day(day, plant, SEED) for day in days]


def test_working_days() -> None:
    month = plans(range(1, 29))

    assert sum(plan.working for plan in month) == 24
    assert [plan.day for plan in month if not plan.working] == [7, 14, 21, 28]
    assert all(plan.planned_t == 0 for plan in month if not plan.working)


@pytest.mark.parametrize("first_day", [1, 29, 57, 85])
def test_monthly_total(first_day: int) -> None:
    month = plans(range(first_day, first_day + 28))

    assert sum(plan.planned_t for plan in month) == pytest.approx(240.0, abs=0.01)


def test_sg_share_range() -> None:
    working = [plan for plan in plans(range(1, 113)) if plan.working]

    assert all(0.2 <= plan.sg_share <= 0.6 for plan in working)


def test_common_random_numbers() -> None:
    plant = load_plant_config()

    day3_first = [plan_day(3, plant, SEED), plan_day(50, plant, SEED)]
    day50_first = [plan_day(50, plant, SEED), plan_day(3, plant, SEED)]

    assert day3_first == list(reversed(day50_first))
