"""The processing pipeline: simulate, ingest and roll up a window, then run analysis steps."""

from collections.abc import Callable
from dataclasses import dataclass, field
from itertools import pairwise

from sqlalchemy import Connection, func, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from urjanetra.analytics.anomaly import (
    CLOSE_AFTER_SECONDS,
    AnomalyModels,
    anomaly_events,
    close_quiet_events,
    features_15min,
    train_anomaly,
)
from urjanetra.analytics.anomaly import LOOKBACK_SECONDS as ANOMALY_LOOKBACK_SECONDS
from urjanetra.analytics.baseline import fit_baselines, load_models, store_models
from urjanetra.analytics.health import HealthyRef, health_for_day, health_row, learn_healthy
from urjanetra.analytics.kpis import shift_kpis
from urjanetra.analytics.mv import (
    VERIFY_HOUR,
    drift_finding,
    guardrail_for_day,
    learn_mv_references,
    record_outcome,
    store_day,
    update_counted,
    verify_day,
)
from urjanetra.analytics.rules import (
    RuleReferences,
    WasteEventDraft,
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
from urjanetra.runtime.planning import next_working_day, plan_day_ahead, planned_heats
from urjanetra.sim.answer_key import write_labels
from urjanetra.sim.effects import PlantBehaviour, behaviour_for
from urjanetra.sim.engine import PlantSimulator
from urjanetra.sim.scenario import Scenario, load_scenario
from urjanetra.store.tables import motor_health, waste_event
from urjanetra.workflow.alerts import AlertChannel, send_alerts
from urjanetra.workflow.catalogue import ActionSpec, load_catalogue
from urjanetra.workflow.constraints import constraint_context
from urjanetra.workflow.decisions import active_actions
from urjanetra.workflow.recommend import (
    finding_from_event,
    finding_from_health,
    recommend,
)

SHIFT_END_HOURS = (6, 14, 22)
PLANNING_HOUR = 18
RULE_REFERENCES_KEY = "rule_references"


@dataclass
class RuntimeContext:
    conn: Connection
    plant: PlantConfig
    tariff: TariffConfig
    scenario: Scenario
    seed: int
    simulator: PlantSimulator
    catalogue: dict[str, ActionSpec]
    # The counterfactual run is the same plant with no scripted events and no decisions.
    counterfactual: bool = False
    # Trained from days 1-28 when first needed; training again gives the same models.
    anomaly_models: AnomalyModels | None = None
    # Each motor's healthy reference, learned from days 1-28 when first needed.
    healthy_refs: dict[str, HealthyRef] | None = None
    # Where alerts go besides the in-app preview. Only the running app sets one, so seeding
    # never sends a real message.
    alert_channel: AlertChannel | None = None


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
        window_steps=[detect_and_recommend, verify_savings, notify],
        daily_steps=[freeze_baseline, assess_machines],
        planning_steps=[plan_melting],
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
    assessed = [
        health_for_day(ctx.conn, None if refs is None else refs[m.id], m.id, day)
        for m in ctx.plant.motors
    ]
    rows = [health_row(health) for health in assessed]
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
    day_end = day_start_ts(day + 1)
    findings = [f for f in (finding_from_health(health) for health in assessed) if f is not None]
    if findings:
        context = constraint_context(ctx.conn, ctx.plant, day_end)
        recommend(ctx.conn, findings, ctx.catalogue, context, day_end)


def verify_savings(ctx: RuntimeContext, start_ts: int, end_ts: int) -> None:
    """Verify each production date whose night shift ended in the window: its savings, its
    guardrails and, when they drift, a proposal to revert the change behind it."""
    for verified_ts in _hour_marks(start_ts, end_ts, (VERIFY_HOUR,)):
        production_day = day_index(verified_ts) - 1
        if production_day <= LEARNING_DAYS:
            continue
        refs = learn_mv_references(ctx.conn)
        rows = verify_day(ctx.conn, ctx.plant, production_day, load_models(ctx.conn), refs)
        store_day(ctx.conn, rows, guardrail_for_day(ctx.conn, production_day, refs), refs)
        update_counted(ctx.conn, production_day)
        finding = drift_finding(ctx.conn, production_day)
        if finding is not None:
            context = constraint_context(ctx.conn, ctx.plant, verified_ts)
            recommend(ctx.conn, [finding], ctx.catalogue, context, verified_ts)
        record_outcome(ctx.conn, production_day, verified_ts)


def detect_and_recommend(ctx: RuntimeContext, start_ts: int, end_ts: int) -> None:
    """Run the waste rules and the anomaly detector on the window, then recommend.

    Both detectors feed one recommendation pass, in the order things were found, so a finding
    always sees the recommendations made from earlier findings.
    """
    drafts = _waste_drafts(ctx, start_ts, end_ts) + _anomaly_drafts(ctx, start_ts, end_ts)
    first_new_id = (ctx.conn.execute(select(func.max(waste_event.c.id))).scalar_one() or 0) + 1
    found = []
    for event_id, draft in zip(store_events(ctx.conn, drafts), drafts, strict=True):
        is_new = event_id >= first_new_id
        # A draft that only closes an earlier event has nothing new to recommend.
        if draft.end_ts is not None and not is_new:
            continue
        finding = finding_from_event(event_id, draft, ctx.plant)
        if finding is not None:
            found.append((draft.detected_ts if is_new else end_ts, event_id, finding))
    for found_ts, _, finding in sorted(found, key=lambda item: (item[0], item[1])):
        context = constraint_context(ctx.conn, ctx.plant, found_ts)
        recommend(ctx.conn, [finding], ctx.catalogue, context, found_ts)


def plan_melting(ctx: RuntimeContext, day: int) -> None:
    """At 18:00 on a working day of the improvement phase, plan the next working day."""
    if day <= LEARNING_DAYS:
        return
    ts = day_start_ts(day) + PLANNING_HOUR * 3600
    practice = behaviour_at(ctx, ts).practice
    target_day = next_working_day(day)
    plan_day_ahead(
        ctx.conn,
        ctx.plant,
        ctx.tariff,
        ctx.seed,
        practice,
        ctx.catalogue,
        target_day,
        ts,
        demand_request=ctx.scenario.demand_request(target_day, ts),
    )


def notify(ctx: RuntimeContext, start_ts: int, end_ts: int) -> None:
    """Send the alerts for what happened up to the end of the window."""
    send_alerts(ctx.conn, end_ts, ctx.alert_channel)


def _waste_drafts(ctx: RuntimeContext, start_ts: int, end_ts: int) -> list[WasteEventDraft]:
    """The waste rules' drafts, learning the rules' references when day 28 ends."""
    stored = get_state(ctx.conn, RULE_REFERENCES_KEY)
    refs = None if stored is None else RuleReferences.from_json(stored)
    if refs is None and end_ts >= day_start_ts(LEARNING_DAYS + 1):
        refs = learn_references(ctx.conn, ctx.plant, 1, LEARNING_DAYS)
        set_state(ctx.conn, RULE_REFERENCES_KEY, refs.to_json())
    return evaluate_rules(ctx.conn, refs, ctx.plant, ctx.tariff, start_ts, end_ts)


def _anomaly_drafts(ctx: RuntimeContext, start_ts: int, end_ts: int) -> list[WasteEventDraft]:
    """The anomaly detector's drafts for the window's 15-minute slots, from day 29."""
    if end_ts < day_start_ts(LEARNING_DAYS + 1):
        return []
    if ctx.anomaly_models is None:
        training = features_15min(ctx.conn, day_start_ts(1), day_start_ts(LEARNING_DAYS + 1))
        ctx.anomaly_models = train_anomaly(training, ctx.seed)
    features = features_15min(ctx.conn, start_ts - ANOMALY_LOOKBACK_SECONDS, end_ts)
    drafts = anomaly_events(ctx.anomaly_models, features, ctx.tariff)
    # An occurrence whose end was already known before this window was closed by an earlier one.
    current = [d for d in drafts if d.end_ts is None or d.end_ts + CLOSE_AFTER_SECONDS > start_ts]
    reported = {d.channel for d in current}
    quiet = [d for d in close_quiet_events(ctx.conn, end_ts) if d.channel not in reported]
    return current + quiet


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
        catalogue=load_catalogue(),
        counterfactual=counterfactual,
    )


def load_context(conn: Connection, alert_channel: AlertChannel | None = None) -> RuntimeContext:
    """Context for a database that was seeded earlier, using the seed and scenario it records."""
    seed, scenario_name = get_state(conn, "seed"), get_state(conn, "scenario")
    if seed is None or scenario_name is None:
        raise RuntimeError("this database has no seed or scenario; seed the story first")
    ctx = make_context(conn, int(seed), scenario_name)
    ctx.alert_channel = alert_channel
    return ctx


def behaviour_at(ctx: RuntimeContext, ts: int) -> PlantBehaviour:
    """The plant at `ts`: scripted events, and the actions in force. The counterfactual has
    neither."""
    if ctx.counterfactual:
        return behaviour_for({}, [], ctx.plant, ts)
    actions = active_actions(ctx.conn, ts)
    return behaviour_for(actions, ctx.scenario.active_events(ts), ctx.plant, ts)


def run_window(ctx: RuntimeContext, pipeline: Pipeline, start_ts: int, end_ts: int) -> None:
    """Simulate, ingest and roll up [start_ts, end_ts), then run the pipeline's steps."""
    # Split at event starts inside the window so an event begins at its exact minute.
    event_starts = (
        set()
        if ctx.counterfactual
        else {e.start_ts for e in ctx.scenario.events if start_ts < e.start_ts < end_ts}
    )
    for part_start, part_end in pairwise(sorted({start_ts, end_ts, *event_starts})):
        behaviour = behaviour_at(ctx, part_start)
        plan = None if ctx.counterfactual else planned_heats(ctx.conn, part_start)
        window = ctx.simulator.simulate_window(part_start, part_end, behaviour, plan)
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
