"""The simulation clock: status, Story-mode seek, Live mode, stepping and reset."""

from datetime import timedelta

from fastapi import APIRouter, Request

from urjanetra.api.deps import (
    NOT_SEEDED,
    Context,
    close_database,
    get_engine,
    open_database,
    restore_learned_models,
)
from urjanetra.api.errors import ERROR_RESPONSES, ApiError
from urjanetra.api.schemas import Chapter, ModeRequest, SeekRequest, SimStatus, StepRequest
from urjanetra.domain.time import (
    LEARNING_DAYS,
    SIM_DAY_1,
    day_index,
    day_start_ts,
    minutes_since_midnight,
)
from urjanetra.runtime.clock import SimClock
from urjanetra.runtime.pipeline import RuntimeContext, load_context
from urjanetra.runtime.story import branch_at, restore_runtime, step_live
from urjanetra.settings import Settings

router = APIRouter(prefix="/api/sim", tags=["sim"], responses=ERROR_RESPONSES)

MINUTES_PER_DAY = 24 * 60


@router.get("", response_model=SimStatus)
def get_status(ctx: Context) -> SimStatus:
    return sim_status(ctx)


@router.post("/seek", response_model=SimStatus)
def seek(request: SeekRequest, ctx: Context) -> SimStatus:
    clock = SimClock(ctx.conn)
    if clock.mode() != "story":
        raise ApiError(409, "Seeking works in Story mode only. Reset the demo to return to it.")
    if not 1 <= request.day <= ctx.scenario.days:
        raise ApiError(422, f"Day must be between 1 and {ctx.scenario.days}.")
    minute = MINUTES_PER_DAY if request.time is None else minutes_since_midnight(request.time)
    clock.set_now(day_start_ts(request.day) + minute * 60)
    return sim_status(ctx)


@router.post("/mode", response_model=SimStatus)
def set_mode(request: ModeRequest, ctx: Context) -> SimStatus:
    clock = SimClock(ctx.conn)
    if request.mode == clock.mode():
        return sim_status(ctx)
    if request.mode == "story":
        raise ApiError(409, "Reset the demo to return to Story mode.")
    branch_at(ctx, clock.now())
    return sim_status(ctx)


@router.post("/step", response_model=SimStatus)
def step(request: StepRequest, ctx: Context) -> SimStatus:
    if SimClock(ctx.conn).mode() != "live":
        raise ApiError(409, "Stepping forward needs Live mode. Switch to Live mode first.")
    step_live(ctx, request.minutes)
    return sim_status(ctx)


@router.post("/reset", response_model=SimStatus)
def reset(request: Request) -> SimStatus:
    """Restore the seeded story at its landing day, for everyone viewing the demo."""
    settings: Settings = request.app.state.settings
    close_database(request.app)
    try:
        restore_runtime(settings.data_dir)
    except FileNotFoundError as error:
        raise ApiError(503, NOT_SEEDED) from error
    finally:
        open_database(request.app)
        # The story comes back as seeded, so what Live mode learned from its own days 1-28 is
        # stale.
        restore_learned_models(request.app)
    with get_engine(request).begin() as conn:
        return sim_status(load_context(conn))


def sim_status(ctx: RuntimeContext) -> SimStatus:
    clock = SimClock(ctx.conn)
    now = clock.now()
    # The clock marks the end of the simulated data, so the day shown is the last minute's day.
    day = day_index(now - 60)
    return SimStatus(
        mode=clock.mode(),
        now_ts=now,
        day=day,
        week=(day - 1) // 7 + 1,
        phase="learning" if day <= LEARNING_DAYS else "improving",
        date=SIM_DAY_1 + timedelta(days=day - 1),
        total_days=ctx.scenario.days,
        landing_day=ctx.scenario.landing_day,
        chapters=[
            Chapter(day=c.day, title=c.title, screen=c.screen) for c in ctx.scenario.chapters
        ],
    )
