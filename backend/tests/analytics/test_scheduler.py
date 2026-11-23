import json
import time
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

import pytest
from pydantic import TypeAdapter
from sqlalchemy import select

from urjanetra.analytics.scheduler import (
    HOLD_ALLOWANCE,
    SHIFT_SLOTS,
    FurnaceSpec,
    SchedulePlan,
    ScheduleRequest,
    TariffKind,
    build_plan,
    habit_plan,
    plan_kw_by_slot,
)
from urjanetra.domain.config import load_plant_config, load_tariff_config, load_tariff_presets
from urjanetra.domain.melting import SCRAP_ENERGY_FACTOR, SUPERHEAT_KWH_PER_T_C
from urjanetra.domain.tariff import day_segments, price_inr_per_kwh
from urjanetra.domain.time import day_start_ts
from urjanetra.runtime.planning import (
    DAILY_MAX_NODES,
    DAILY_TIME_LIMIT_S,
    TARIFF_KINDS,
    with_tariff,
)
from urjanetra.sim.heats import BASELINE_PRACTICE, HeatSpec, split_into_heats
from urjanetra.sim.production import plan_day
from urjanetra.sim.rng import Stream, rng_for
from urjanetra.store.db import make_engine
from urjanetra.store.tables import alert, channel, interval_15min, schedule_plan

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

# Two standard deviations above the usual tapping temperature.
HOT_TAP_C = 20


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


def test_melting_is_planned_for_rusty_scrap_tapped_hot(
    typical: tuple[ScheduleRequest, SchedulePlan],
) -> None:
    """The planned load covers the longest likely melts, so real heats do not spill past it."""
    req, plan = typical
    furnace = req.furnaces[0]
    longest = max(SCRAP_ENERGY_FACTOR.values()) + HOT_TAP_C * SUPERHEAT_KWH_PER_T_C / 620
    hold_kwh = req.hold_target_min * HOLD_ALLOWANCE * furnace.holding_kw / 60
    melt_kwh = sum(
        heat.charge_t * req.melt_energy_kwh_per_t[heat.alloy] + furnace.fixed_loss_kwh
        for heat in req.heats
    )

    planned_kwh = (sum(plan_kw_by_slot(req, plan)) - sum(req.aux_forecast_kw)) * 0.25

    assert planned_kwh >= melt_kwh * longest + hold_kwh * len(req.heats) - 1


def test_demand_limit(typical: tuple[ScheduleRequest, SchedulePlan]) -> None:
    req, plan = typical

    assert max(plan_kw_by_slot(req, plan)) <= req.demand_limit_kw + 1e-6


def test_a_demand_response_request_keeps_melting_out_of_its_hours() -> None:
    # 14:00 to 16:00 is cheap solar time, so without the request the plan would melt there.
    afternoon = range(56, 64)
    req = replace(request(), slot_demand_limit_kw=dict.fromkeys(afternoon, 400.0))

    plan = build_plan(req)

    assert plan.status in ("optimal", "feasible")
    assert max(plan_kw_by_slot(req, plan)[slot] for slot in afternoon) <= 400.0 + 1e-6
    response = next(m for m in plan.margins if m.limit == "demand_response_kw")
    assert response.value == 400.0
    assert response.smallest_margin >= 0
    assert response.at_slot in afternoon


def test_no_demand_response_margin_without_a_request(
    typical: tuple[ScheduleRequest, SchedulePlan],
) -> None:
    _, plan = typical

    assert "demand_response_kw" not in [margin.limit for margin in plan.margins]


def test_a_day_can_be_planned_for_another_states_tariff_hours() -> None:
    jammu_kashmir = next(p for p in load_tariff_presets() if p.id == "jammu_kashmir").tariff

    req = with_tariff(request(), jammu_kashmir)
    plan, habit = build_plan(req), habit_plan(req)

    # Jammu and Kashmir bills 06:00 to 09:00 and 17:00 to 22:00 as peak hours.
    assert req.slot_tariff[24:36] == ["peak"] * 12
    assert req.slot_tariff[68:88] == ["peak"] * 20
    assert req.prices_inr_per_kwh[24] == pytest.approx(9.0)
    assert plan.peak_share < habit.peak_share
    assert plan.cost_inr < habit.cost_inr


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


@pytest.mark.slow
def test_the_demand_response_day_stays_under_the_requested_load(demo_story: Path) -> None:
    """DR1 asks for less than 400 kW from 14:00 to 16:00 on day 100, the day after notice."""
    window_start = day_start_ts(100) + 14 * 3600
    engine = make_engine(demo_story)
    with engine.connect() as conn:
        stored = json.loads(
            conn.execute(
                select(schedule_plan.c.plan_json)
                .where(schedule_plan.c.plan_date == "2026-04-14")
                .order_by(schedule_plan.c.id.desc())
            )
            .scalars()
            .first()
            or "{}"
        )
        incomer = conn.execute(select(channel.c.id).where(channel.c.code == "INC")).scalar_one()
        load_kw = (
            conn.execute(
                select(interval_15min.c.kw_avg).where(
                    interval_15min.c.channel_id == incomer,
                    interval_15min.c.ts_start >= window_start,
                    interval_15min.c.ts_start < window_start + 2 * 3600,
                )
            )
            .scalars()
            .all()
        )
        alerts = (
            conn.execute(
                select(alert.c.body).where(alert.c.type == "plan_for_approval_demand_response")
            )
            .scalars()
            .all()
        )
    engine.dispose()

    assert stored["demand_response"]["limit_kw"] == 400.0
    assert len(load_kw) == 8
    assert max(load_kw) < 400.0
    assert any("under 400 kW from 14:00 to 16:00" in body for body in alerts)
