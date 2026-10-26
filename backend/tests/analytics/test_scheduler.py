import time
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

import pytest
from pydantic import TypeAdapter
from sqlalchemy import select

from urjanetra.analytics.scheduler import (
    SHIFT_SLOTS,
    FurnaceSpec,
    SchedulePlan,
    ScheduleRequest,
    TariffKind,
    build_plan,
    habit_plan,
    plan_kw_by_slot,
)
from urjanetra.domain.config import load_plant_config, load_tariff_config
from urjanetra.domain.tariff import day_segments, price_inr_per_kwh
from urjanetra.domain.time import day_start_ts
from urjanetra.runtime.planning import DAILY_MAX_NODES, DAILY_TIME_LIMIT_S, TARIFF_KINDS
from urjanetra.sim.heats import BASELINE_PRACTICE, HeatSpec, split_into_heats
from urjanetra.sim.production import plan_day
from urjanetra.sim.rng import Stream, rng_for
from urjanetra.store.db import make_engine
from urjanetra.store.tables import channel, interval_15min

SEED = 42
PLAN_DAY = 32
# The story's real request for day 34, as the pipeline built it on day 33 at 18:00.
STORY_REQUEST = Path(__file__).parent / "data" / "plan_request_day34.json"
# The furnace practice once holding, lid and full-heat fixes are in effect.
IMPROVED = replace(
    BASELINE_PRACTICE,
    hold_mean_min=15.0,
    lid_open_fraction=0.15,
    charge_mean_t=0.98,
    melt_energy_factor=0.98,
)


def request(day: int = PLAN_DAY, heats: list[HeatSpec] | None = None) -> ScheduleRequest:
    plant, tariff = load_plant_config(), load_tariff_config()
    production = plan_day(day, plant, SEED)
    if heats is None:
        heats = split_into_heats(
            production, IMPROVED, plant, rng_for(SEED, day, Stream.HEAT_PRACTICE)
        )
    prices: list[float] = []
    kinds: list[TariffKind] = []
    for segment in day_segments(tariff):
        for _ in range(segment.start_minute, segment.end_minute, 15):
            prices.append(price_inr_per_kwh(segment.slot, tariff))
            kinds.append(TARIFF_KINDS[segment.slot])
    return ScheduleRequest(
        day=day,
        heats=heats,
        furnaces=[
            FurnaceSpec(f.code, f.rated_kw, f.holding_kw, f.fixed_loss_kwh) for f in plant.furnaces
        ],
        prices_inr_per_kwh=prices,
        aux_forecast_kw=[95.0] * 96,
        demand_limit_kw=plant.demand_limit_kw,
        mould_rate_t_per_slot=sum(h.charge_t for h in heats) / 96,
        mould_store_t=plant.mould_store_t,
        mould_start_t=plant.mould_store_t / 2,
        crew_max={shift: limit for shift, limit in plant.crew_max.items()},
        hold_target_min=IMPROVED.hold_mean_min,
        melt_energy_kwh_per_t={
            alloy: kwh * IMPROVED.melt_energy_factor
            for alloy, kwh in plant.melting_energy_kwh_per_t.items()
        },
        slot_tariff=kinds,
        time_limit_s=5,
    )


@pytest.fixture(scope="module")
def typical() -> tuple[ScheduleRequest, SchedulePlan]:
    req = request()
    return req, build_plan(req)


def test_every_heat_once(typical: tuple[ScheduleRequest, SchedulePlan]) -> None:
    req, plan = typical

    assert plan.status in ("optimal", "feasible")
    assert sorted(heat.heat_no for heat in plan.heats) == sorted(h.heat_no for h in req.heats)


def test_no_overlap(typical: tuple[ScheduleRequest, SchedulePlan]) -> None:
    _, plan = typical
    by_furnace: dict[str, list[tuple[int, int]]] = {}
    for heat in plan.heats:
        end = heat.start_slot + heat.melt_slots + heat.hold_slots
        by_furnace.setdefault(heat.furnace, []).append((heat.start_slot, end))

    for intervals in by_furnace.values():
        ordered = sorted(intervals)
        assert all(end <= next_start for (_, end), (next_start, _) in pairwise(ordered))
    assert all(end <= 96 for intervals in by_furnace.values() for _, end in intervals)


def test_demand_limit(typical: tuple[ScheduleRequest, SchedulePlan]) -> None:
    req, plan = typical

    assert max(plan_kw_by_slot(req, plan)) <= req.demand_limit_kw + 1e-6


def test_mould_store_bounds(typical: tuple[ScheduleRequest, SchedulePlan]) -> None:
    req, plan = typical
    tonnes = {h.heat_no: h.charge_t for h in req.heats}
    tapped = [0.0] * 96
    for heat in plan.heats:
        tapped[heat.start_slot + heat.melt_slots + heat.hold_slots - 1] += tonnes[heat.heat_no]

    levels, level = [], req.mould_start_t
    for slot in range(96):
        level += req.mould_rate_t_per_slot - tapped[slot]
        levels.append(level)

    assert min(levels) >= -1e-6
    assert max(levels) <= req.mould_store_t + 1e-6
    assert levels[-1] == pytest.approx(req.mould_start_t)


def test_crew_limits(typical: tuple[ScheduleRequest, SchedulePlan]) -> None:
    req, plan = typical

    for shift, slots in SHIFT_SLOTS.items():
        starts = sum(heat.start_slot in slots for heat in plan.heats)
        assert starts <= req.crew_max[shift], shift
    assert sum(heat.start_slot in SHIFT_SLOTS["C"] for heat in plan.heats) <= 3


def test_typical_day(typical: tuple[ScheduleRequest, SchedulePlan]) -> None:
    req, plan = typical
    habit = habit_plan(req)

    assert len(req.heats) == 11
    assert sum(h.charge_t for h in req.heats) == pytest.approx(10.0, abs=0.6)
    assert plan.peak_share <= 0.12
    assert plan.cost_inr < habit.cost_inr
    # The usual pattern puts about 30% of furnace energy in peak hours.
    assert habit.peak_share == pytest.approx(0.30, abs=0.05)


def test_daily_plan_stops_after_a_fixed_search() -> None:
    # The daily planner used to stop CBC after 2 seconds, so its plans depended on how fast the
    # machine was, and seeding the story twice gave different results (PRD.md F13).
    req = replace(
        TypeAdapter(ScheduleRequest).validate_json(STORY_REQUEST.read_bytes()),
        time_limit_s=DAILY_TIME_LIMIT_S,
        max_nodes=DAILY_MAX_NODES,
    )

    plans = [build_plan(req), build_plan(req), build_plan(replace(req, time_limit_s=120))]

    assert len({tuple((h.heat_no, h.furnace, h.start_slot) for h in p.heats) for p in plans}) == 1
    assert plans[0].explanation == (
        "This is the best plan found in a limited search. It meets every limit but may not be "
        "the cheapest possible."
    )


def test_infeasible_named() -> None:
    plan = build_plan(replace(request(), demand_limit_kw=500.0, time_limit_s=2))

    assert plan.status == "infeasible"
    assert plan.explanation is not None
    assert "demand limit" in plan.explanation


def test_time_limit() -> None:
    base = request()
    extra = [replace(h, heat_no=100 + i) for i, h in enumerate(base.heats[:3])]
    busy = replace(
        base,
        heats=base.heats + extra,
        mould_rate_t_per_slot=sum(h.charge_t for h in base.heats + extra) / 96,
        crew_max={"A": 6, "B": 6, "C": 3},
        time_limit_s=1,
    )

    started = time.perf_counter()
    plan = build_plan(busy)

    assert len(busy.heats) == 14
    assert time.perf_counter() - started < 3
    assert plan.status in ("optimal", "feasible", "infeasible")


@pytest.mark.slow
def test_plan_replay(demo_story: Path) -> None:
    """Day 32 follows its approved plan; the plant's 15-minute demand stays within the limit."""
    engine = make_engine(demo_story)
    with engine.connect() as connection:
        incomer = connection.execute(
            select(channel.c.id).where(channel.c.code == "INC")
        ).scalar_one()
        demand = (
            connection.execute(
                select(interval_15min.c.kw_avg).where(
                    interval_15min.c.channel_id == incomer,
                    interval_15min.c.ts_start >= day_start_ts(PLAN_DAY),
                    interval_15min.c.ts_start < day_start_ts(PLAN_DAY + 1),
                )
            )
            .scalars()
            .all()
        )
    engine.dispose()

    assert len(demand) == 96
    assert max(demand) <= load_plant_config().demand_limit_kw
