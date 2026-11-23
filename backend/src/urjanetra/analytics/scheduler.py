"""Time-of-Day melting scheduler (ARCHITECTURE.md section 6.9).

It produces a plan for people to approve and never controls a furnace. The day is 96 slots of
15 minutes. The decision is when each heat starts; the two furnaces are identical, so a plan in
which at most two heats run at once is assigned to furnaces afterwards (an interval graph with
at most two overlapping intervals can always be coloured with two colours). This halves the
model and removes the symmetry between the furnaces.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from typing import Literal

import pulp

from urjanetra.domain.melting import LONGEST_MELT_FACTOR
from urjanetra.sim.heats import HABIT_FIRST_START_MIN, HABIT_LAST_START_MARGIN_MIN, HeatSpec

SLOTS = 96
SLOT_MINUTES = 15
SLOT_HOURS = SLOT_MINUTES / 60
# Holding times vary from heat to heat around the target. Each heat keeps its furnace for 1.7
# times the target (about the 95th percentile), so the next heat does not start beneath it.
HOLD_ALLOWANCE = 1.7
# Melting takes longer with rusty scrap or a hot tap. Each heat is planned for the longest likely
# melt, so a real heat does not spill melting power into a slot planned for the next one.
MELT_ALLOWANCE = LONGEST_MELT_FACTOR
GAP_REL = 0.005
# Shift C runs from 22:00 to 06:00, so on a day's grid it holds the first and the last slots.
SHIFT_SLOTS: dict[str, tuple[int, ...]] = {
    "A": tuple(range(24, 56)),
    "B": tuple(range(56, 88)),
    "C": tuple(range(24)) + tuple(range(88, 96)),
}
LIMIT_NAMES = {
    "demand": "the demand limit",
    "mould": "the mould store",
    "crew": "the crew limits",
}

TariffKind = Literal["peak", "solar", "normal"]
PlanStatus = Literal["optimal", "feasible", "infeasible"]


@dataclass(frozen=True)
class FurnaceSpec:
    code: str
    rated_kw: float
    holding_kw: float
    # Energy to heat the crucible itself, on top of the metal's melting energy.
    fixed_loss_kwh: float = 0.0


@dataclass(frozen=True)
class ScheduleRequest:
    day: int
    heats: list[HeatSpec]
    furnaces: list[FurnaceSpec]
    prices_inr_per_kwh: list[float]
    aux_forecast_kw: list[float]
    demand_limit_kw: float
    mould_rate_t_per_slot: float
    mould_store_t: float
    mould_start_t: float
    crew_max: dict[str, int]
    hold_target_min: float
    melt_energy_kwh_per_t: dict[str, float]
    # The tariff slot of each 15-minute slot, for the peak, solar and normal shares.
    slot_tariff: list[TariffKind] = field(default_factory=list)
    time_limit_s: int = 20
    # Stop after this many branch-and-bound nodes. Unlike a time limit, this gives the same plan
    # on any machine.
    max_nodes: int | None = None
    # Power kept free below the demand limit for what the plan cannot know exactly.
    demand_headroom_kw: float = 0.0
    # A lower limit for some slots, from a DISCOM's demand-response request.
    slot_demand_limit_kw: dict[int, float] = field(default_factory=dict)


@dataclass(frozen=True)
class PlannedHeat:
    heat_no: int
    furnace: str
    start_slot: int
    melt_slots: int
    hold_slots: int


@dataclass(frozen=True)
class Margin:
    limit: str
    value: float
    smallest_margin: float
    at_slot: int


@dataclass(frozen=True)
class SchedulePlan:
    status: PlanStatus
    heats: list[PlannedHeat]
    cost_inr: float
    peak_share: float
    solar_share: float
    normal_share: float
    margins: list[Margin]
    explanation: str | None


@dataclass(frozen=True)
class _HeatShape:
    """A heat's furnace power in each slot from its start, and when it taps."""

    heat_no: int
    tonnes: float
    melt_slots: int
    # Slots spent melting from start to end, at full rated power.
    full_melt_slots: int
    kw: tuple[float, ...]

    @property
    def slots(self) -> int:
        return len(self.kw)


def build_plan(req: ScheduleRequest) -> SchedulePlan:
    """The cheapest plan that meets every limit, or an infeasible plan saying which limit blocks."""
    shapes = _shapes(req)
    solved = _solve(req, shapes, relaxed=frozenset())
    if solved is None:
        groups = explain_infeasible(req)
        if groups:
            explanation = (
                "No plan meets every limit. A plan would be possible without "
                + " or ".join(groups)
                + "."
            )
        else:
            explanation = "No plan meets every limit, even with one limit relaxed."
        return SchedulePlan("infeasible", [], 0.0, 0.0, 0.0, 0.0, [], explanation)
    starts, status = solved
    plan = _evaluate(req, shapes, starts, status)
    if status == "feasible":
        searched = (
            f"in {req.time_limit_s} seconds" if req.max_nodes is None else "in a limited search"
        )
        return replace(
            plan,
            explanation=f"This is the best plan found {searched}. It meets every limit but may "
            "not be the cheapest possible.",
        )
    return plan


def habit_plan(req: ScheduleRequest) -> SchedulePlan:
    """The plant's usual pattern: heats spread evenly over the day, alternating furnaces."""
    shapes = _shapes(req)
    first = math.ceil(HABIT_FIRST_START_MIN / SLOT_MINUTES)
    window = SLOTS - first - math.ceil(HABIT_LAST_START_MARGIN_MIN / SLOT_MINUTES)
    gap = window // (len(shapes) - 1) if len(shapes) > 1 else 0
    starts = {
        shape.heat_no: min(first + position * gap, SLOTS - shape.slots)
        for position, shape in enumerate(sorted(shapes, key=lambda s: s.heat_no))
    }
    return _evaluate(req, shapes, starts, "feasible", alternate=True)


def explain_infeasible(req: ScheduleRequest) -> list[str]:
    """The limits that, relaxed one at a time, would make a plan possible."""
    shapes = _shapes(req)
    return [
        LIMIT_NAMES[group]
        for group in LIMIT_NAMES
        if _solve(req, shapes, relaxed=frozenset({group})) is not None
    ]


def plan_kw_by_slot(req: ScheduleRequest, plan: SchedulePlan) -> list[float]:
    """Furnace power plus the auxiliary forecast in each slot, for the demand check."""
    shapes = {shape.heat_no: shape for shape in _shapes(req)}
    total = list(req.aux_forecast_kw)
    for heat in plan.heats:
        for offset, kw in enumerate(shapes[heat.heat_no].kw):
            total[heat.start_slot + offset] += kw
    return total


def _shapes(req: ScheduleRequest) -> list[_HeatShape]:
    furnace = req.furnaces[0]
    if any(
        (f.rated_kw, f.holding_kw) != (furnace.rated_kw, furnace.holding_kw) for f in req.furnaces
    ):
        raise ValueError("the scheduler assumes identical furnaces")
    hold_min = req.hold_target_min * HOLD_ALLOWANCE
    shapes = []
    for heat in req.heats:
        melt_kwh = heat.charge_t * req.melt_energy_kwh_per_t[heat.alloy] + furnace.fixed_loss_kwh
        melt_min = melt_kwh * MELT_ALLOWANCE / furnace.rated_kw * 60
        total_slots = math.ceil((melt_min + hold_min) / SLOT_MINUTES)
        kw = []
        for slot in range(total_slots):
            start, end = slot * SLOT_MINUTES, (slot + 1) * SLOT_MINUTES
            melting = max(0.0, min(end, melt_min) - start)
            holding = max(0.0, min(end, melt_min + hold_min) - max(start, melt_min))
            kw.append((melting * furnace.rated_kw + holding * furnace.holding_kw) / SLOT_MINUTES)
        shapes.append(
            _HeatShape(
                heat_no=heat.heat_no,
                tonnes=heat.charge_t,
                melt_slots=math.ceil(melt_min / SLOT_MINUTES),
                full_melt_slots=math.floor(melt_min / SLOT_MINUTES),
                kw=tuple(kw),
            )
        )
    return shapes


def _solve(
    req: ScheduleRequest, shapes: Sequence[_HeatShape], relaxed: frozenset[str]
) -> tuple[dict[int, int], PlanStatus] | None:
    """Start slot of each heat, and whether optimality was proven; None if infeasible."""
    problem = pulp.LpProblem("melting_plan", pulp.LpMinimize)
    starts = {
        (shape.heat_no, t): problem.add_variable(f"start_{shape.heat_no}_{t}", 0, 1, cat="Binary")
        for shape in shapes
        for t in range(SLOTS - shape.slots + 1)
    }
    shape_of = {shape.heat_no: shape for shape in shapes}
    problem += pulp.lpSum(
        var * _cost_inr(req, shape_of[heat_no], t) for (heat_no, t), var in starts.items()
    )
    by_heat: dict[int, list[tuple[int, pulp.LpVariable]]] = {}
    for (heat_no, t), var in starts.items():
        by_heat.setdefault(heat_no, []).append((t, var))
    for heat_no, options in by_heat.items():
        problem += pulp.lpSum(var for _, var in options) == 1, f"once_{heat_no}"

    # When two furnaces melting at once would break the demand limit, at most one heat can be
    # fully melting in any slot. The demand constraints imply this, but saying it directly
    # lets the solver find good plans in about a second instead of searching for minutes.
    one_melting = "demand" not in relaxed and (
        2 * req.furnaces[0].rated_kw + min(req.aux_forecast_kw) > req.demand_limit_kw
    )
    for slot in range(SLOTS):
        running = []
        melting = []
        power = []
        for heat_no, options in by_heat.items():
            shape = shape_of[heat_no]
            for t, var in options:
                if t <= slot < t + shape.slots:
                    running.append(var)
                    power.append(shape.kw[slot - t] * var)
                    if slot - t < shape.full_melt_slots:
                        melting.append(var)
        problem += pulp.lpSum(running) <= len(req.furnaces), f"furnaces_{slot}"
        if "demand" not in relaxed:
            problem += (
                pulp.lpSum(power) + req.aux_forecast_kw[slot]
                <= _demand_limit(req, slot) - req.demand_headroom_kw,
                f"demand_{slot}",
            )
        if one_melting:
            problem += pulp.lpSum(melting) <= 1, f"one_melting_{slot}"

    if "mould" not in relaxed:
        level = req.mould_start_t
        for slot in range(SLOTS):
            tapped = pulp.lpSum(
                shape_of[heat_no].tonnes * var
                for heat_no, options in by_heat.items()
                for t, var in options
                if t + shape_of[heat_no].slots - 1 == slot
            )
            level = level + req.mould_rate_t_per_slot - tapped
            problem += level >= 0, f"moulds_left_{slot}"
            problem += level <= req.mould_store_t, f"store_full_{slot}"

    if "crew" not in relaxed:
        for shift, shift_slots in SHIFT_SLOTS.items():
            problem += (
                pulp.lpSum(var for (_, t), var in starts.items() if t in shift_slots)
                <= req.crew_max[shift],
                f"crew_{shift}",
            )

    problem.solve(
        pulp.PULP_CBC_CMD(
            timeLimit=req.time_limit_s, gapRel=GAP_REL, maxNodes=req.max_nodes, msg=False
        )
    )
    if problem.sol_status not in (pulp.LpSolutionOptimal, pulp.LpSolutionIntegerFeasible):
        return None
    chosen = {
        heat_no: next(t for t, var in options if (var.value() or 0) > 0.5)
        for heat_no, options in by_heat.items()
    }
    status: PlanStatus = "optimal" if problem.sol_status == pulp.LpSolutionOptimal else "feasible"
    return chosen, status


def _demand_limit(req: ScheduleRequest, slot: int) -> float:
    return min(req.demand_limit_kw, req.slot_demand_limit_kw.get(slot, req.demand_limit_kw))


def _cost_inr(req: ScheduleRequest, shape: _HeatShape, start: int) -> float:
    return sum(
        kw * SLOT_HOURS * req.prices_inr_per_kwh[start + offset]
        for offset, kw in enumerate(shape.kw)
    )


def _evaluate(
    req: ScheduleRequest,
    shapes: Sequence[_HeatShape],
    starts: dict[int, int],
    status: PlanStatus,
    alternate: bool = False,
) -> SchedulePlan:
    """Cost, tariff shares and the margin left on each limit for a set of start slots."""
    shape_of = {shape.heat_no: shape for shape in shapes}
    order = sorted(starts, key=lambda heat_no: (starts[heat_no], heat_no))
    furnaces = [furnace.code for furnace in req.furnaces]
    free_at = dict.fromkeys(furnaces, 0)
    heats = []
    for position, heat_no in enumerate(order):
        shape, start = shape_of[heat_no], starts[heat_no]
        if alternate:
            furnace = furnaces[position % len(furnaces)]
        else:
            # Any furnace free by the start will do; at most two heats overlap, so one is free.
            furnace = min(furnaces, key=lambda code: (free_at[code] > start, free_at[code]))
        free_at[furnace] = start + shape.slots
        heats.append(
            PlannedHeat(heat_no, furnace, start, shape.melt_slots, shape.slots - shape.melt_slots)
        )

    furnace_kw = [0.0] * SLOTS
    tapped = [0.0] * SLOTS
    starts_in = dict.fromkeys(SHIFT_SLOTS, 0)
    for heat in heats:
        shape = shape_of[heat.heat_no]
        for offset, kw in enumerate(shape.kw):
            furnace_kw[heat.start_slot + offset] += kw
        tapped[heat.start_slot + shape.slots - 1] += shape.tonnes
        for shift, shift_slots in SHIFT_SLOTS.items():
            starts_in[shift] += heat.start_slot in shift_slots

    kwh = [kw * SLOT_HOURS for kw in furnace_kw]
    total_kwh = sum(kwh) or 1.0
    kinds = req.slot_tariff or ["normal"] * SLOTS
    share = {
        kind: sum(e for e, k in zip(kwh, kinds, strict=True) if k == kind) / total_kwh
        for kind in ("peak", "solar", "normal")
    }

    demand_left = [
        req.demand_limit_kw - furnace_kw[t] - req.aux_forecast_kw[t] for t in range(SLOTS)
    ]
    levels, level = [], req.mould_start_t
    for slot in range(SLOTS):
        level += req.mould_rate_t_per_slot - tapped[slot]
        levels.append(level)
    store_left = [min(lvl, req.mould_store_t - lvl) for lvl in levels]
    crew_left = {shift: req.crew_max[shift] - count for shift, count in starts_in.items()}
    tightest_shift = min(crew_left, key=lambda shift: crew_left[shift])
    margins = [
        Margin(
            "demand_limit_kw",
            req.demand_limit_kw,
            min(demand_left),
            demand_left.index(min(demand_left)),
        ),
        Margin(
            "mould_store_t", req.mould_store_t, min(store_left), store_left.index(min(store_left))
        ),
        Margin(
            f"crew_shift_{tightest_shift}",
            float(req.crew_max[tightest_shift]),
            float(crew_left[tightest_shift]),
            SHIFT_SLOTS[tightest_shift][0],
        ),
    ]
    if req.slot_demand_limit_kw:
        response_left = {
            slot: limit - furnace_kw[slot] - req.aux_forecast_kw[slot]
            for slot, limit in req.slot_demand_limit_kw.items()
        }
        tightest = min(response_left, key=lambda slot: (response_left[slot], slot))
        margins.append(
            Margin(
                "demand_response_kw",
                min(req.slot_demand_limit_kw.values()),
                response_left[tightest],
                tightest,
            )
        )
    return SchedulePlan(
        status=status,
        heats=sorted(heats, key=lambda heat: heat.heat_no),
        cost_inr=sum(e * p for e, p in zip(kwh, req.prices_inr_per_kwh, strict=True)),
        peak_share=share["peak"],
        solar_share=share["solar"],
        normal_share=share["normal"],
        margins=margins,
        explanation=None,
    )
