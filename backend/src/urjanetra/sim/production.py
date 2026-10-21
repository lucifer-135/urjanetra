"""Daily production plan: tonnes of liquid metal and SG iron share for each simulated day."""

from dataclasses import dataclass

import numpy as np

from urjanetra.domain.config import PlantConfig
from urjanetra.domain.time import is_working_day
from urjanetra.sim.rng import Stream, rng_for

# One simulated "month" is 4 weeks with 24 working days (PRD.md section 7.2).
DAYS_PER_MONTH = 28
# Keeps the daily product mix inside the range the baseline model is trained on.
SG_SHARE_MIN = 0.2
SG_SHARE_MAX = 0.6


@dataclass(frozen=True)
class DayProductionPlan:
    day: int
    working: bool
    planned_t: float
    sg_share: float


def plan_day(day: int, plant: PlantConfig, seed: int) -> DayProductionPlan:
    if not is_working_day(day):
        return DayProductionPlan(day=day, working=False, planned_t=0.0, sg_share=0.0)

    first_day = (day - 1) // DAYS_PER_MONTH * DAYS_PER_MONTH + 1
    month_days = [d for d in range(first_day, first_day + DAYS_PER_MONTH) if is_working_day(d)]
    draws = {d: _daily_draw(d, plant, seed) for d in month_days}
    # The month's working days are rescaled to meet the monthly order book exactly
    # (mean tonnes per day × working days, 240 t in the deck's model).
    order_book_t = plant.production.mean_t_per_day * len(month_days)
    scale = order_book_t / sum(tonnes for tonnes, _ in draws.values())

    tonnes, sg_share = draws[day]
    return DayProductionPlan(day=day, working=True, planned_t=tonnes * scale, sg_share=sg_share)


def _daily_draw(day: int, plant: PlantConfig, seed: int) -> tuple[float, float]:
    production = plant.production
    rng = rng_for(seed, day, Stream.PRODUCTION)
    tonnes = np.clip(
        rng.normal(production.mean_t_per_day, production.sd_t_per_day),
        production.min_t,
        production.max_t,
    )
    sg_share = np.clip(
        rng.normal(production.sg_share_mean, production.sg_share_sd), SG_SHARE_MIN, SG_SHARE_MAX
    )
    return float(tonnes), float(sg_share)
