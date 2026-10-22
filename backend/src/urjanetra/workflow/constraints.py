"""Hard constraint checks before anything is proposed (ARCHITECTURE.md section 6.10).

Four pure functions, matching deck slide 8. A failed check blocks the recommendation with the
reason, and nothing is sent.
"""

from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy import Connection, func, select

from urjanetra.domain.config import PlantConfig
from urjanetra.store.tables import channel, reading_1min
from urjanetra.workflow.catalogue import ActionSpec

# A furnace that ran in the last hour may still be hot, so its coils need cooling.
FURNACE_COOLING_SECONDS = 3600
FURNACE_ON_KW = 1.0
SLOT_MINUTES = 15

ActionParams = dict[str, float]


@dataclass(frozen=True)
class ConstraintContext:
    plant: PlantConfig
    now_ts: int
    # When each furnace last drew power; a furnace that never ran is left out.
    furnace_last_on_ts: dict[str, int]
    # A melting plan's kW in each 15-minute slot of the day, for schedule actions.
    plan_kw_by_slot: list[float] | None


@dataclass(frozen=True)
class CheckResult:
    name: str
    passed: bool
    message: str


@dataclass(frozen=True)
class ConstraintReport:
    passed: bool
    results: tuple[CheckResult, ...]


def constraint_context(
    conn: Connection, plant: PlantConfig, ts: int, plan_kw_by_slot: list[float] | None = None
) -> ConstraintContext:
    """The plant's state at `ts`: when each furnace last drew power in the past two hours."""
    last_on = {}
    for furnace in plant.furnaces:
        channel_id = select(channel.c.id).where(channel.c.code == furnace.code).scalar_subquery()
        latest = conn.execute(
            select(func.max(reading_1min.c.ts)).where(
                reading_1min.c.channel_id == channel_id,
                reading_1min.c.ts >= ts - 2 * FURNACE_COOLING_SECONDS,
                reading_1min.c.ts < ts,
                reading_1min.c.kw > FURNACE_ON_KW,
            )
        ).scalar_one()
        if latest is not None:
            last_on[furnace.code] = int(latest)
    return ConstraintContext(plant, ts, last_on, plan_kw_by_slot)


def check_action(
    action: ActionSpec, params: ActionParams, ctx: ConstraintContext
) -> ConstraintReport:
    """Run the action's checks; an action with no checks passes."""
    results = tuple(CHECKS[name](params, ctx) for name in action.checks)
    return ConstraintReport(passed=all(result.passed for result in results), results=results)


def chemistry_and_tap_temperature(params: ActionParams, ctx: ConstraintContext) -> CheckResult:
    """The action must not change the chemistry or lower the tapping temperature."""
    name = "chemistry_and_tap_temperature"
    if params.get("changes_chemistry", 0.0) > 0:
        return CheckResult(name, False, "This change would alter the chemistry of the heat.")
    drop_c = -params.get("tap_temp_change_c", 0.0)
    if drop_c > 0:
        return CheckResult(
            name,
            False,
            f"This change would lower the tapping temperature by {drop_c:.0f} °C, "
            "below the specification.",
        )
    return CheckResult(name, True, "Chemistry and tapping temperature stay within specification.")


def due_dates_and_shift_plan(params: ActionParams, ctx: ConstraintContext) -> CheckResult:
    """A schedule change must still melt the day's tonnage within the crew limits."""
    name = "due_dates_and_shift_plan"
    shortfall_t = params.get("shortfall_t", 0.0)
    if shortfall_t > 0:
        return CheckResult(
            name, False, f"The plan melts {shortfall_t:.1f} t less than the day's orders need."
        )
    if params.get("crew_over", 0.0) > 0:
        return CheckResult(name, False, "The plan needs more people than a shift has.")
    return CheckResult(name, True, "The day's tonnage is met within the shift crew limits.")


def demand_limit_and_capacity(params: ActionParams, ctx: ConstraintContext) -> CheckResult:
    """No 15-minute slot of a plan may exceed the contract demand limit."""
    name = "demand_limit_and_capacity"
    limit_kw = ctx.plant.demand_limit_kw
    if ctx.plan_kw_by_slot is None:
        return CheckResult(name, True, "Each day's plan is checked before it is proposed.")
    for slot, kw in enumerate(ctx.plan_kw_by_slot):
        if kw > limit_kw:
            minute = slot * SLOT_MINUTES
            return CheckResult(
                name,
                False,
                f"The plan needs {kw:,.0f} kW at {minute // 60:02d}:{minute % 60:02d}, "
                f"above the {limit_kw:,.0f} kW contract limit.",
            )
    return CheckResult(
        name, True, f"Every 15-minute slot stays below the {limit_kw:,.0f} kW contract limit."
    )


def safety_interlocks(params: ActionParams, ctx: ConstraintContext) -> CheckResult:
    """Never switch off all cooling pumps while a furnace is hot, and never bypass an interlock."""
    name = "safety_interlocks"
    if params.get("bypass_interlock", 0.0) > 0:
        return CheckResult(name, False, "This change would bypass a safety interlock.")
    if params.get("pumps_running_min", 1.0) < 1:
        for furnace, last_on in sorted(ctx.furnace_last_on_ts.items()):
            minutes_ago = (ctx.now_ts - last_on) // 60
            if ctx.now_ts - last_on < FURNACE_COOLING_SECONDS:
                return CheckResult(
                    name,
                    False,
                    f"This would switch off all cooling pumps while {furnace} ran "
                    f"{minutes_ago} minutes ago. The furnace coils must never be left "
                    "without cooling.",
                )
    return CheckResult(
        name, True, "At least one cooling pump keeps running while a furnace is hot."
    )


CHECKS: dict[str, Callable[[ActionParams, ConstraintContext], CheckResult]] = {
    "chemistry_and_tap_temperature": chemistry_and_tap_temperature,
    "due_dates_and_shift_plan": due_dates_and_shift_plan,
    "demand_limit_and_capacity": demand_limit_and_capacity,
    "safety_interlocks": safety_interlocks,
}
