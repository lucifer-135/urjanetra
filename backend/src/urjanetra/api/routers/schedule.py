"""Melting plans: the plan for a day compared with the usual pattern, and a new plan in Live mode."""

import datetime as dt
import json

from fastapi import APIRouter
from sqlalchemy import Connection, select

from urjanetra.analytics.scheduler import SchedulePlan, build_plan, habit_plan
from urjanetra.api.deps import Conn, Context
from urjanetra.api.errors import ERROR_RESPONSES, ApiError
from urjanetra.api.schemas import (
    DemandResponseInfo,
    PlanOutcomeInfo,
    SchedulePlanInfo,
    TariffComparisonInfo,
    TariffOptionInfo,
    TariffSegmentInfo,
    TariffShares,
)
from urjanetra.domain.config import TariffConfig, load_tariff_presets
from urjanetra.domain.tariff import day_segments, price_inr_per_kwh
from urjanetra.domain.time import SIM_DAY_1, day_index, day_start_ts, is_working_day
from urjanetra.runtime.clock import SimClock
from urjanetra.runtime.pipeline import behaviour_at
from urjanetra.runtime.planning import (
    DAILY_MAX_NODES,
    DAILY_TIME_LIMIT_S,
    plan_day_ahead,
    schedule_request,
)
from urjanetra.store.tables import recommendation, schedule_plan
from urjanetra.workflow.decisions import current_params, status_as_of

router = APIRouter(prefix="/api/schedule", tags=["schedule"], responses=ERROR_RESPONSES)

OPTIMISE_TIME_LIMIT_S = 20
MODEL_TARIFF_ID = "model"
# Plans are made at 18:00 on the day before (runtime/pipeline.py).
PLANNED_HOURS_BEFORE = 6


@router.get("/tariffs", response_model=list[TariffOptionInfo])
def list_tariffs(ctx: Context) -> list[TariffOptionInfo]:
    """The model plant's tariff hours and other states' hours to compare a plan under."""
    return [
        _tariff_option(
            MODEL_TARIFF_ID,
            "Model plant",
            "The hours assumed for the simulated plant (PRD.md section 7.2).",
            ctx.tariff,
        ),
        *(
            _tariff_option(preset.id, preset.name, preset.source, preset.tariff)
            for preset in load_tariff_presets()
        ),
    ]


@router.get("/{plan_date}/tariffs/{tariff_id}", response_model=TariffComparisonInfo)
def compare_tariff(
    plan_date: dt.date, tariff_id: str, ctx: Context, as_of: int | None = None
) -> TariffComparisonInfo:
    """Plan a working day's heats under another tariff's hours, as known the evening before.

    The plan stops after the same fixed search as the daily plans, so it is only a comparison
    and is not stored or proposed.
    """
    names = {MODEL_TARIFF_ID: ("Model plant", ctx.tariff)} | {
        preset.id: (preset.name, preset.tariff) for preset in load_tariff_presets()
    }
    if tariff_id not in names:
        raise ApiError(404, f"There are no tariff hours called {tariff_id!r}.")
    name, tariff = names[tariff_id]
    day = (plan_date - SIM_DAY_1).days + 1
    if not 1 <= day <= ctx.scenario.days or not is_working_day(day):
        raise ApiError(422, f"{plan_date:%A %d %B} is not a working day of the story.")
    now = as_of if as_of is not None else SimClock(ctx.conn).now()
    ts = min(now, day_start_ts(day) - PLANNED_HOURS_BEFORE * 3600)
    request = ctx.scenario.demand_request(day, ts)
    try:
        req = schedule_request(
            ctx.conn,
            ctx.plant,
            tariff,
            ctx.seed,
            behaviour_at(ctx, ts).practice,
            day,
            ts,
            DAILY_TIME_LIMIT_S,
            DAILY_MAX_NODES,
            request,
        )
    except ValueError as error:
        raise ApiError(
            422, f"There is no earlier working day to forecast the other loads on {plan_date}."
        ) from error
    return TariffComparisonInfo(
        plan_date=plan_date,
        tariff_id=tariff_id,
        name=name,
        plan=_outcome(build_plan(req)),
        habit=_outcome(habit_plan(req)),
        demand_response=(
            None
            if request is None
            else DemandResponseInfo(
                code=request.code,
                start_minute=request.start_minute,
                end_minute=request.end_minute,
                limit_kw=request.limit_kw,
                reason=request.reason,
            )
        ),
    )


def _tariff_option(id_: str, name: str, source: str, tariff: TariffConfig) -> TariffOptionInfo:
    return TariffOptionInfo(
        id=id_,
        name=name,
        source=source,
        segments=[
            TariffSegmentInfo(
                slot=segment.slot.value,
                start_minute=segment.start_minute,
                end_minute=segment.end_minute,
                price_inr_per_kwh=price_inr_per_kwh(segment.slot, tariff),
            )
            for segment in day_segments(tariff)
        ],
    )


def _outcome(plan: SchedulePlan) -> PlanOutcomeInfo:
    return PlanOutcomeInfo(
        status=plan.status,
        cost_inr=plan.cost_inr,
        shares=TariffShares(peak=plan.peak_share, solar=plan.solar_share, normal=plan.normal_share),
    )


@router.get("/{plan_date}", response_model=SchedulePlanInfo)
def get_plan(conn: Conn, plan_date: dt.date, as_of: int | None = None) -> SchedulePlanInfo:
    """The latest plan for `plan_date` made by the sim clock (or `as_of`)."""
    until = as_of if as_of is not None else SimClock(conn).now()
    plan_id = conn.execute(
        select(schedule_plan.c.id)
        .where(
            schedule_plan.c.plan_date == plan_date.isoformat(),
            schedule_plan.c.created_ts <= until,
        )
        .order_by(schedule_plan.c.created_ts.desc(), schedule_plan.c.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    if plan_id is None:
        raise ApiError(404, f"There is no melting plan for {plan_date:%A %d %B} yet.")
    return _plan_info(conn, plan_id, until)


@router.post("/{plan_date}/optimise", response_model=SchedulePlanInfo)
def optimise(plan_date: dt.date, ctx: Context) -> SchedulePlanInfo:
    """Plan a coming working day now, with the full 20 seconds (Live mode only)."""
    clock = SimClock(ctx.conn)
    if clock.mode() != "live":
        raise ApiError(409, "Planning changes the plant, so it needs Live mode.")
    now = clock.now()
    day = (plan_date - SIM_DAY_1).days + 1
    if day <= day_index(now) or day > ctx.scenario.days:
        raise ApiError(422, "A plan can only be made for a coming day of the story.")
    if not is_working_day(day):
        raise ApiError(422, f"{plan_date:%A %d %B} is not a working day.")
    plan_id = plan_day_ahead(
        ctx.conn,
        ctx.plant,
        ctx.tariff,
        ctx.seed,
        behaviour_at(ctx, now).practice,
        ctx.catalogue,
        day,
        now,
        OPTIMISE_TIME_LIMIT_S,
        max_nodes=None,
        demand_request=ctx.scenario.demand_request(day, now),
    )
    return _plan_info(ctx.conn, plan_id, now)


def _plan_info(conn: Connection, plan_id: int, until: int) -> SchedulePlanInfo:
    row = conn.execute(select(schedule_plan).where(schedule_plan.c.id == plan_id)).mappings().one()
    stored = json.loads(row["plan_json"])
    # The melting-plan recommendation that proposed this plan, if any.
    candidates = conn.execute(
        select(recommendation.c.id)
        .where(recommendation.c.action_code == "A6", recommendation.c.created_ts <= until)
        .order_by(recommendation.c.id.desc())
    ).scalars()
    linked = next(
        (rid for rid in candidates if current_params(conn, rid).get("plan_id") == plan_id), None
    )
    return SchedulePlanInfo(
        plan_date=dt.date.fromisoformat(row["plan_date"]),
        day=stored["day"],
        status=row["solver_status"],
        explanation=stored["explanation"],
        created_ts=row["created_ts"],
        plan_cost_inr=row["plan_cost_inr"],
        habit_cost_inr=row["habit_cost_inr"],
        heats=stored["heats"],
        habit_heats=stored["habit_heats"],
        shares=stored["shares"],
        habit_shares=stored["habit_shares"],
        margins=json.loads(row["margins_json"]),
        kw_by_slot=stored["kw_by_slot"],
        recommendation_id=linked,
        recommendation_status=None if linked is None else status_as_of(conn, linked, until).value,
        demand_response=stored.get("demand_response"),
    )
