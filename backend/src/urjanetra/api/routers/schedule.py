"""Melting plans: the plan for a day compared with the usual pattern, and a new plan in Live mode."""

import datetime as dt
import json

from fastapi import APIRouter
from sqlalchemy import Connection, select

from urjanetra.api.deps import Conn, Context
from urjanetra.api.errors import ERROR_RESPONSES, ApiError
from urjanetra.api.schemas import SchedulePlanInfo
from urjanetra.domain.time import SIM_DAY_1, day_index, is_working_day
from urjanetra.runtime.clock import SimClock
from urjanetra.runtime.pipeline import behaviour_at
from urjanetra.runtime.planning import plan_day_ahead
from urjanetra.store.tables import recommendation, schedule_plan
from urjanetra.workflow.decisions import current_params, status_as_of

router = APIRouter(prefix="/api/schedule", tags=["schedule"], responses=ERROR_RESPONSES)

OPTIMISE_TIME_LIMIT_S = 20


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
    )
