"""The processing pipeline: simulate, ingest and roll up a window, then run analysis steps."""

from collections.abc import Callable
from dataclasses import dataclass, field
from itertools import pairwise

from sqlalchemy import Connection
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from urjanetra.analytics.anomaly import (
    AnomalyModels,
    anomaly_events,
    features_15min,
    train_anomaly,
)
from urjanetra.analytics.baseline import fit_baselines, store_models
from urjanetra.analytics.health import HealthyRef, health_for_day, health_row, learn_healthy
from urjanetra.analytics.kpis import shift_kpis
from urjanetra.analytics.rules import (
    RuleReferences,
    evaluate_rules,
    learn_references,
    store_events,
)
from urjanetra.domain.config import PlantConfig, TariffConfig, load_plant_config, load_tariff_config
from urjanetra.domain.time import (
    LEARNING_DAYS,
    day_index,
    day_start_ts,
    is_working_day,
    shift_of,
)
from urjanetra.ingest.rollup import INTERVAL_SECONDS, rollup_15min, rollup_shift
from urjanetra.ingest.service import ingest
from urjanetra.runtime.clock import get_state, set_state
from urjanetra.sim.answer_key import write_labels
from urjanetra.sim.effects import PlantBehaviour, behaviour_for
from urjanetra.sim.engine import PlantSimulator
from urjanetra.sim.scenario import Scenario, load_scenario
from urjanetra.store.tables import motor_health

SHIFT_END_HOURS = (6, 14, 22)
PLANNING_HOUR = 18
RULE_REFERENCES_KEY = "rule_references"
ANOMALY_LOOKBACK_SECONDS = 2 * INTERVAL_SECONDS


@dataclass
class RuntimeContext:
    conn: Connection
    plant: PlantConfig
    tariff: TariffConfig
    scenario: Scenario
    seed: int
    simulator: PlantSimulator
    # The counterfactual run is the same plant with no scripted events and no decisions.
    counterfactual: bool = False
    # Trained from days 1-28 when first needed; training again gives the same models.
    anomaly_models: AnomalyModels | None = None
    # Each motor's healthy reference, learned from days 1-28 when first needed.
    healthy_refs: dict[str, HealthyRef] | None = None


WindowStep = Callable[[RuntimeContext, int, int], None]
DailyStep = Callable[[RuntimeContext, int], None]
PlanningStep = Callable[[RuntimeContext, int], None]


@dataclass
class Pipeline:
    window_steps: list[WindowStep] = field(default_factory=list)
    daily_steps: list[DailyStep] = field(default_factory=list)
    planning_steps: list[PlanningStep] = field(default_factory=list)


def default_pipeline() -> Pipeline:
    """Analysis steps run after each window, at 18:00 and at day end. Later tasks add theirs."""
    return Pipeline(
        window_steps=[detect_waste, detect_anomalies],
        daily_steps=[freeze_baseline, assess_machines],
    )


def freeze_baseline(ctx: RuntimeContext, day: int) -> None:
    """Fit the baseline once, when the learning phase ends; it never changes after that."""
    if day != LEARNING_DAYS:
        return
    # Day 28's shift C ends at 06:00 on day 29, after this fit, so it is not part of it.
    shifts = shift_kpis(ctx.conn, ctx.plant, 1, LEARNING_DAYS)
    store_models(ctx.conn, fit_baselines(shifts))


def assess_machines(ctx: RuntimeContext, day: int) -> None:
    """Record each motor's health for the day that just ended."""
    refs = None
    if day > LEARNING_DAYS:
        if ctx.healthy_refs is None:
            ctx.healthy_refs = {m.id: learn_healthy(ctx.conn, m.id) for m in ctx.plant.motors}
        refs = ctx.healthy_refs
    rows = [
        health_row(health_for_day(ctx.conn, None if refs is None else refs[m.id], m.id, day))
        for m in ctx.plant.motors
    ]
    insert = sqlite_insert(motor_health)
    ctx.conn.execute(
        insert.on_conflict_do_update(
            index_elements=[motor_health.c.motor_id, motor_health.c.date],
            set_={
                column: insert.excluded[column]
                for column in ("health_score", "state", "days_to_alarm", "evidence_json")
            },
        ),
        rows,
    )


def detect_waste(ctx: RuntimeContext, start_ts: int, end_ts: int) -> None:
    """Run the waste rules on the window, learning their references when day 28 ends."""
    stored = get_state(ctx.conn, RULE_REFERENCES_KEY)
    refs = None if stored is None else RuleReferences.from_json(stored)
    if refs is None and end_ts >= day_start_ts(LEARNING_DAYS + 1):
        refs = learn_references(ctx.conn, ctx.plant, 1, LEARNING_DAYS)
        set_state(ctx.conn, RULE_REFERENCES_KEY, refs.to_json())
    drafts = evaluate_rules(ctx.conn, refs, ctx.plant, ctx.tariff, start_ts, end_ts)
    store_events(ctx.conn, drafts)


def detect_anomalies(ctx: RuntimeContext, start_ts: int, end_ts: int) -> None:
    """Score the window's 15-minute slots once the learning phase has ended."""
    if end_ts < day_start_ts(LEARNING_DAYS + 1):
        return
    if ctx.anomaly_models is None:
        training = features_15min(ctx.conn, day_start_ts(1), day_start_ts(LEARNING_DAYS + 1))
        ctx.anomaly_models = train_anomaly(training, ctx.seed)
    # Two slots of look-back find a run that began, or ended, at the edge of the window.
    features = features_15min(ctx.conn, start_ts - ANOMALY_LOOKBACK_SECONDS, end_ts)
    drafts = anomaly_events(ctx.anomaly_models, features, ctx.tariff)
    # A run that ended before this window was reported by an earlier one.
    store_events(ctx.conn, [d for d in drafts if d.end_ts is None or d.end_ts >= start_ts])


def make_context(
    conn: Connection, seed: int, scenario_name: str, counterfactual: bool = False
) -> RuntimeContext:
    plant, tariff, scenario = (
        load_plant_config(),
        load_tariff_config(),
        load_scenario(scenario_name),
    )
    return RuntimeContext(
        conn=conn,
        plant=plant,
        tariff=tariff,
        scenario=scenario,
        seed=seed,
        simulator=PlantSimulator(plant, tariff, scenario, seed),
        counterfactual=counterfactual,
    )


def load_context(conn: Connection) -> RuntimeContext:
    """Context for a database that was seeded earlier, using the seed and scenario it records."""
    seed, scenario_name = get_state(conn, "seed"), get_state(conn, "scenario")
    if seed is None or scenario_name is None:
        raise RuntimeError("this database has no seed or scenario; seed the story first")
    return make_context(conn, int(seed), scenario_name)


def behaviour_at(ctx: RuntimeContext, ts: int) -> PlantBehaviour:
    # Approved actions join here once the workflow exists (PLAN.md Task 15).
    events = [] if ctx.counterfactual else ctx.scenario.active_events(ts)
    return behaviour_for({}, events, ctx.plant, ts)


def run_window(ctx: RuntimeContext, pipeline: Pipeline, start_ts: int, end_ts: int) -> None:
    """Simulate, ingest and roll up [start_ts, end_ts), then run the pipeline's steps."""
    # Split at event starts inside the window so an event begins at its exact minute.
    event_starts = (
        set()
        if ctx.counterfactual
        else {e.start_ts for e in ctx.scenario.events if start_ts < e.start_ts < end_ts}
    )
    for part_start, part_end in pairwise(sorted({start_ts, end_ts, *event_starts})):
        window = ctx.simulator.simulate_window(part_start, part_end, behaviour_at(ctx, part_start))
        ingest(ctx.conn, window.batch)
        write_labels(ctx.conn, window.labels)

    first_interval = start_ts - start_ts % INTERVAL_SECONDS
    last_interval = -(-end_ts // INTERVAL_SECONDS) * INTERVAL_SECONDS
    rollup_15min(ctx.conn, ctx.tariff, first_interval, last_interval)
    for boundary in _hour_marks(start_ts, end_ts, SHIFT_END_HOURS):
        rollup_shift(ctx.conn, ctx.tariff, shift_of(boundary - 1))

    for window_step in pipeline.window_steps:
        window_step(ctx, start_ts, end_ts)
    for boundary in _hour_marks(start_ts, end_ts, (PLANNING_HOUR,)):
        if is_working_day(day_index(boundary)):
            for planning_step in pipeline.planning_steps:
                planning_step(ctx, day_index(boundary))
    if end_ts == day_start_ts(day_index(end_ts - 1) + 1):
        for daily_step in pipeline.daily_steps:
            daily_step(ctx, day_index(end_ts - 1))


def _hour_marks(start_ts: int, end_ts: int, hours: tuple[int, ...]) -> list[int]:
    """Timestamps of the given plant hours that fall in (start_ts, end_ts]."""
    marks = []
    for day in range(day_index(start_ts), day_index(end_ts) + 1):
        for hour in hours:
            mark = day_start_ts(day) + hour * 3600
            if start_ts < mark <= end_ts:
                marks.append(mark)
    return marks
