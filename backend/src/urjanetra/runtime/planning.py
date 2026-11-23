"""Day-ahead melting plans: what the planner is asked, what it proposes, what the plant follows.

The plant knows tomorrow's heats (the production plan split into heats with the current
practice), so the scheduler plans those exact heats; once the supervisor approves the plan (A6),
the simulated plant starts each heat when the plan says.
"""

import json
import time
from collections.abc import Mapping
from dataclasses import asdict, replace

from sqlalchemy import Connection, insert, select

from urjanetra.analytics.scheduler import (
    FurnaceSpec,
    SchedulePlan,
    ScheduleRequest,
    TariffKind,
    build_plan,
    habit_plan,
    plan_kw_by_slot,
)
from urjanetra.domain.config import PlantConfig, TariffConfig
from urjanetra.domain.tariff import TariffSlot, day_segments, price_inr_per_kwh
from urjanetra.domain.time import day_date, day_index, day_start_ts, is_working_day
from urjanetra.sim.heats import FurnacePractice, HeatSpec, ScheduledHeat, split_into_heats
from urjanetra.sim.production import plan_day
from urjanetra.sim.rng import Stream, rng_for
from urjanetra.sim.scenario import DemandResponse
from urjanetra.store.tables import channel, interval_15min, schedule_plan
from urjanetra.workflow.catalogue import ActionSpec
from urjanetra.workflow.constraints import constraint_context
from urjanetra.workflow.decisions import active_actions
from urjanetra.workflow.recommend import Finding, recommend

# Daily plans stop after a fixed search, counted in branch-and-bound nodes rather than seconds,
# so seeding the story gives the same plans on any machine (PRD.md F13). With its one-melting
# cut the scheduler finds a plan close to its 20-second result within 200 nodes, which take one
# to four seconds; the story makes about 70 plans. The time limit only guards a slow machine.
# The dashboard's "optimise" uses the full 20 seconds with no node limit.
DAILY_MAX_NODES = 200
DAILY_TIME_LIMIT_S = 20
# Lid openings, holding times and the auxiliary loads vary around what the plan assumes, so
# plans keep this much below the demand limit (replayed plans otherwise overshot by up to 26 kW).
DEMAND_HEADROOM_KW = 75.0
FORECAST_WORKING_DAYS = 7
TARIFF_KINDS: dict[TariffSlot, TariffKind] = {
    TariffSlot.PEAK: "peak",
    TariffSlot.SOLAR: "solar",
    TariffSlot.NORMAL: "normal",
}
SLOT_SECONDS = 900


def next_working_day(day: int) -> int:
    following = day + 1
    while not is_working_day(following):
        following += 1
    return following


def schedule_request(
    conn: Connection,
    plant: PlantConfig,
    tariff: TariffConfig,
    seed: int,
    practice: FurnacePractice,
    day: int,
    ts: int,
    time_limit_s: int,
    max_nodes: int | None,
    demand_request: DemandResponse | None = None,
) -> ScheduleRequest:
    """Plan `day` as known at `ts`: its heats, prices, the auxiliary forecast and the limits."""
    production = plan_day(day, plant, seed)
    heats = split_into_heats(production, practice, plant, rng_for(seed, day, Stream.HEAT_PRACTICE))
    prices, kinds = tariff_prices(tariff)
    return ScheduleRequest(
        day=day,
        heats=heats,
        furnaces=[
            FurnaceSpec(f.code, f.rated_kw, f.holding_kw, f.fixed_loss_kwh) for f in plant.furnaces
        ],
        prices_inr_per_kwh=prices,
        aux_forecast_kw=aux_forecast(conn, ts),
        demand_limit_kw=plant.demand_limit_kw,
        # Moulding runs through the working day at the pace of the day's metal.
        mould_rate_t_per_slot=sum(heat.charge_t for heat in heats) / len(prices),
        mould_store_t=plant.mould_store_t,
        mould_start_t=plant.mould_store_t / 2,
        crew_max={shift: limit for shift, limit in plant.crew_max.items()},
        hold_target_min=practice.hold_mean_min,
        melt_energy_kwh_per_t={
            alloy: kwh * practice.melt_energy_factor
            for alloy, kwh in plant.melting_energy_kwh_per_t.items()
        },
        slot_tariff=kinds,
        time_limit_s=time_limit_s,
        max_nodes=max_nodes,
        demand_headroom_kw=DEMAND_HEADROOM_KW,
        slot_demand_limit_kw=(
            {}
            if demand_request is None
            else dict.fromkeys(demand_request.slots, demand_request.limit_kw)
        ),
    )


def tariff_prices(tariff: TariffConfig) -> tuple[list[float], list[TariffKind]]:
    """The price and the tariff slot of each 15-minute slot of the day."""
    prices: list[float] = []
    kinds: list[TariffKind] = []
    for segment in day_segments(tariff):
        for _ in range(segment.start_minute, segment.end_minute, SLOT_SECONDS // 60):
            prices.append(price_inr_per_kwh(segment.slot, tariff))
            kinds.append(TARIFF_KINDS[segment.slot])
    return prices, kinds


def with_tariff(req: ScheduleRequest, tariff: TariffConfig) -> ScheduleRequest:
    """The same day's request, priced with another tariff's hours."""
    prices, kinds = tariff_prices(tariff)
    return replace(req, prices_inr_per_kwh=prices, slot_tariff=kinds)


def aux_forecast(conn: Connection, ts: int) -> list[float]:
    """Average auxiliary power (incomer minus furnaces) in each slot over recent working days."""
    first = day_index(ts) - 1
    days: list[int] = []
    while len(days) < FORECAST_WORKING_DAYS and first >= 1:
        if is_working_day(first):
            days.append(first)
        first -= 1
    codes = {code: id_ for code, id_ in conn.execute(select(channel.c.code, channel.c.id))}
    sign = {codes["INC"]: 1.0, codes["F1"]: -1.0, codes["F2"]: -1.0}
    totals = [0.0] * 96
    for day in days:
        start = day_start_ts(day)
        for channel_id, ts_start, kw in conn.execute(
            select(
                interval_15min.c.channel_id, interval_15min.c.ts_start, interval_15min.c.kw_avg
            ).where(
                interval_15min.c.channel_id.in_(list(sign)),
                interval_15min.c.ts_start >= start,
                interval_15min.c.ts_start < start + 96 * SLOT_SECONDS,
            )
        ):
            totals[(ts_start - start) // SLOT_SECONDS] += sign[channel_id] * kw
    if not days:
        raise ValueError("there is no working day before the plan to forecast the auxiliary load")
    return [total / len(days) for total in totals]


def plan_day_ahead(
    conn: Connection,
    plant: PlantConfig,
    tariff: TariffConfig,
    seed: int,
    practice: FurnacePractice,
    catalogue: Mapping[str, ActionSpec],
    target_day: int,
    ts: int,
    time_limit_s: int = DAILY_TIME_LIMIT_S,
    max_nodes: int | None = DAILY_MAX_NODES,
    demand_request: DemandResponse | None = None,
) -> int:
    """Plan `target_day`, store the plan and propose it (A6); return the plan's id."""
    req = schedule_request(
        conn, plant, tariff, seed, practice, target_day, ts, time_limit_s, max_nodes, demand_request
    )
    started = time.perf_counter()
    plan = build_plan(req)
    solve_seconds = time.perf_counter() - started
    habit = habit_plan(req)
    plan_id = _store_plan(conn, req, plan, habit, ts, solve_seconds, demand_request)
    if plan.status == "infeasible":
        return plan_id
    finding = Finding(
        action_code="A6",
        target=None,
        source_type="schedule_plan",
        source_id=plan_id,
        params={"plan_id": float(plan_id), "plan_day": float(target_day)},
        # Moving melting to cheaper hours saves money, not energy.
        expected_kwh_per_day=0.0,
        expected_inr_per_day=habit.cost_inr - plan.cost_inr,
        evidence={
            "peak_share": plan.peak_share,
            "solar_share": plan.solar_share,
            "habit_peak_share": habit.peak_share,
            "plan_cost_inr": plan.cost_inr,
            "habit_cost_inr": habit.cost_inr,
        },
    )
    context = constraint_context(conn, plant, ts, plan_kw_by_slot(req, plan))
    recommend(conn, [finding], catalogue, context, ts)
    return plan_id


def planned_heats(conn: Connection, ts: int) -> list[ScheduledHeat] | None:
    """The approved melting plan for the day of `ts`, as heats the simulated plant starts."""
    in_force = active_actions(conn, ts).get("A6")
    if in_force is None or int(in_force["plan_day"]) != day_index(ts):
        return None
    plan_json = conn.execute(
        select(schedule_plan.c.plan_json).where(schedule_plan.c.id == int(in_force["plan_id"]))
    ).scalar_one()
    return [
        ScheduledHeat(
            spec=HeatSpec(heat["heat_no"], heat["alloy"], heat["charge_t"]),
            furnace=heat["furnace"],
            start_ts=heat["start_ts"],
        )
        for heat in json.loads(plan_json)["heats"]
    ]


def plan_heats_json(req: ScheduleRequest, plan: SchedulePlan) -> list[dict[str, object]]:
    specs = {heat.heat_no: heat for heat in req.heats}
    return [
        {
            **asdict(heat),
            "alloy": specs[heat.heat_no].alloy,
            "charge_t": specs[heat.heat_no].charge_t,
            "start_ts": day_start_ts(req.day) + heat.start_slot * SLOT_SECONDS,
        }
        for heat in plan.heats
    ]


def _store_plan(
    conn: Connection,
    req: ScheduleRequest,
    plan: SchedulePlan,
    habit: SchedulePlan,
    ts: int,
    solve_seconds: float,
    demand_request: DemandResponse | None,
) -> int:
    def shares(p: SchedulePlan) -> dict[str, float]:
        return {"peak": p.peak_share, "solar": p.solar_share, "normal": p.normal_share}

    result = conn.execute(
        insert(schedule_plan).values(
            plan_date=day_date(req.day).isoformat(),
            created_ts=ts,
            solver_status=plan.status,
            habit_cost_inr=habit.cost_inr,
            plan_cost_inr=plan.cost_inr,
            peak_share=plan.peak_share,
            solar_share=plan.solar_share,
            margins_json=json.dumps([asdict(margin) for margin in plan.margins]),
            plan_json=json.dumps(
                {
                    "day": req.day,
                    "explanation": plan.explanation,
                    "heats": plan_heats_json(req, plan),
                    "habit_heats": plan_heats_json(req, habit),
                    "shares": shares(plan),
                    "habit_shares": shares(habit),
                    "kw_by_slot": plan_kw_by_slot(req, plan) if plan.heats else [],
                    # Wall time to build the plan, for target R4's 20-second limit.
                    "solve_seconds": round(solve_seconds, 2),
                    "demand_response": (
                        None
                        if demand_request is None
                        else {
                            "code": demand_request.code,
                            "start_minute": demand_request.start_minute,
                            "end_minute": demand_request.end_minute,
                            "limit_kw": demand_request.limit_kw,
                            "reason": demand_request.reason,
                        }
                    ),
                }
            ),
        )
    )
    key = result.inserted_primary_key
    if key is None:
        raise RuntimeError("the database did not return the id of the new plan")
    return int(key[0])
