"""Story and Live modes: seeding the story, branching from a time, stepping forward, resetting."""

import shutil
import time
from dataclasses import dataclass
from datetime import date
from itertools import pairwise
from pathlib import Path

from sqlalchemy import Connection, Table, delete, select, update

from urjanetra.analytics.mv import last_verified_day, update_counted
from urjanetra.domain.time import (
    LEARNING_DAYS,
    ShiftKey,
    day_date,
    day_index,
    day_start_ts,
    minutes_since_midnight,
    shift_bounds,
)
from urjanetra.ingest.rollup import INTERVAL_SECONDS
from urjanetra.runtime.autopilot import apply_scripted_decisions
from urjanetra.runtime.clock import SimClock, set_state
from urjanetra.runtime.learned import LearnedModels, save_learned
from urjanetra.runtime.pipeline import (
    RULE_REFERENCES_KEY,
    Pipeline,
    RuntimeContext,
    default_pipeline,
    load_context,
    make_context,
    run_window,
)
from urjanetra.sim.answer_key import delete_labels_after
from urjanetra.store.db import create_schema, load_reference_data, make_engine
from urjanetra.store.tables import (
    alert,
    baseline_model,
    guardrail_day,
    heat,
    interval_15min,
    motor_health,
    motor_reading,
    mv_day,
    reading_1min,
    recommendation,
    schedule_plan,
    shift_energy,
    shift_production,
    sim_state,
    waste_event,
)
from urjanetra.workflow.events import forget_events_from

STORY_FILE = "story.sqlite"
COUNTERFACTUAL_FILE = "counterfactual.sqlite"
RUNTIME_FILE = "runtime.sqlite"
SEED_WINDOW_SECONDS = 3600
LIVE_WINDOW_SECONDS = INTERVAL_SECONDS


@dataclass(frozen=True)
class SeedReport:
    days: int
    story_path: Path
    counterfactual_path: Path
    seconds: float
    # Scripted decisions that found no recommendation to act on.
    skipped_decisions: list[str]


def seed_story(
    out_dir: Path, seed: int = 42, scenario: str = "demo", days: int | None = None
) -> SeedReport:
    """Write the story (events and decisions) and its counterfactual (neither) to out_dir.

    `days` limits seeding to the first days of the scenario, for quick checks and tests.
    """
    started = time.perf_counter()
    out_dir.mkdir(parents=True, exist_ok=True)
    story_path = out_dir / STORY_FILE
    counterfactual_path = out_dir / COUNTERFACTUAL_FILE
    seeded_days, skipped, learned = _seed_database(
        story_path, seed, scenario, days, counterfactual=False
    )
    _seed_database(counterfactual_path, seed, scenario, days, counterfactual=True)
    save_learned(out_dir, learned)
    return SeedReport(
        days=seeded_days,
        story_path=story_path,
        counterfactual_path=counterfactual_path,
        seconds=time.perf_counter() - started,
        skipped_decisions=skipped,
    )


def branch_at(ctx: RuntimeContext, ts: int) -> None:
    """Forget everything recorded from `ts` on and continue from there in Live mode."""
    if ts % 60:
        raise ValueError(f"branch time {ts} must be on the minute")
    conn = ctx.conn
    conn.execute(delete(reading_1min).where(reading_1min.c.ts >= ts))
    conn.execute(delete(motor_reading).where(motor_reading.c.ts >= ts))
    # A 15-minute interval that ends after the branch time is incomplete, so it goes too.
    conn.execute(delete(interval_15min).where(interval_15min.c.ts_start + INTERVAL_SECONDS > ts))
    conn.execute(delete(heat).where(heat.c.tap_ts >= ts))
    _delete_shifts_ending_after(conn, shift_production, ts)
    _delete_shifts_ending_after(conn, shift_energy, ts)
    conn.execute(delete(alert).where(alert.c.sent_ts >= ts))
    # A reply after the branch time has not been sent yet.
    conn.execute(update(alert).where(alert.c.reply_ts >= ts).values(reply_code=None, reply_ts=None))
    conn.execute(delete(recommendation).where(recommendation.c.created_ts >= ts))
    conn.execute(delete(schedule_plan).where(schedule_plan.c.created_ts >= ts))
    conn.execute(delete(waste_event).where(waste_event.c.detected_ts >= ts))
    # An event that ended after the branch time was still open then.
    conn.execute(update(waste_event).where(waste_event.c.end_ts > ts).values(end_ts=None))
    # The event log is hash-chained, so it is linked again after the removed events.
    forget_events_from(conn, ts)
    delete_labels_after(conn, ts)
    # The baseline is fitted when its last training day ends, so a branch on or before that
    # day comes before the fit and the Live run fits its own.
    conn.execute(delete(baseline_model).where(baseline_model.c.trained_to >= day_index(ts)))
    # Health for a day is recorded when the day ends, so the branch day's is in the future.
    branch_date = day_date(day_index(ts)).isoformat()
    conn.execute(delete(motor_health).where(motor_health.c.date >= branch_date))
    # Verification after the branch time is in the future, and so are the guardrail checks
    # that counted earlier days retroactively.
    verified = last_verified_day(ts - 1)
    later_dates = day_date(verified + 1).isoformat()
    conn.execute(delete(mv_day).where(mv_day.c.date >= later_dates))
    conn.execute(delete(guardrail_day).where(guardrail_day.c.date >= later_dates))
    conn.execute(update(mv_day).values(counted=False))
    update_counted(conn, verified)
    # The waste rules' references are learned when day 28 ends too.
    if day_index(ts) <= LEARNING_DAYS:
        conn.execute(delete(sim_state).where(sim_state.c.key == RULE_REFERENCES_KEY))
        ctx.anomaly_models = None
        ctx.healthy_refs = None
    clock = SimClock(conn)
    clock.set_now(ts)
    clock.set_mode("live")


def step_live(ctx: RuntimeContext, minutes: int) -> None:
    """Simulate forward from the clock in 15-minute windows, using the decisions made so far."""
    clock = SimClock(ctx.conn)
    if clock.mode() != "live":
        raise RuntimeError("Switch to Live mode before stepping forward.")
    if minutes <= 0:
        raise ValueError(f"minutes must be positive, got {minutes}")
    start = clock.now()
    end = start + minutes * 60
    quarter_marks = range(
        start - start % LIVE_WINDOW_SECONDS + LIVE_WINDOW_SECONDS, end, LIVE_WINDOW_SECONDS
    )
    pipeline = default_pipeline()
    for window_start, window_end in pairwise([start, *quarter_marks, end]):
        run_window(ctx, pipeline, window_start, window_end)
    clock.set_now(end)


def reset_runtime(data_dir: Path) -> Path:
    """Replace the runtime database with a fresh copy of the seeded story."""
    story = data_dir / STORY_FILE
    if not story.exists():
        raise FileNotFoundError(f"{story} does not exist; run `urjanetra seed` first")
    runtime = data_dir / RUNTIME_FILE
    _remove_database(runtime)
    shutil.copyfile(story, runtime)
    return runtime


def restore_runtime(data_dir: Path) -> Path:
    """A fresh copy of the seeded story, with the clock at the scenario's landing time.

    The hosted demo starts here and Reset demo comes back here (PRD.md F14). A story seeded with
    fewer days than the landing day keeps its own end.
    """
    runtime = reset_runtime(data_dir)
    engine = make_engine(runtime)
    try:
        with engine.begin() as conn:
            clock = SimClock(conn)
            scenario = load_context(conn).scenario
            landing = day_start_ts(scenario.landing_day) + 60 * minutes_since_midnight(
                scenario.landing_time
            )
            clock.set_now(min(clock.now(), landing))
    finally:
        # Pooled connections hold the file open, which blocks replacing it again on Windows.
        engine.dispose()
    return runtime


def _seed_database(
    path: Path, seed: int, scenario: str, days: int | None, counterfactual: bool
) -> tuple[int, list[str], LearnedModels]:
    """Seed one database; return the days seeded, the scripted decisions skipped and the
    models learned from days 1-28 (none when the seed ends before day 29)."""
    _remove_database(path)
    engine = make_engine(path)
    create_schema(engine)
    with engine.begin() as conn:
        ctx = make_context(conn, seed, scenario, counterfactual=counterfactual)
        total_days = ctx.scenario.days if days is None else days
        if not 1 <= total_days <= ctx.scenario.days:
            raise ValueError(f"days must be between 1 and {ctx.scenario.days}, got {total_days}")
        load_reference_data(conn, ctx.plant)
        set_state(conn, "seed", str(seed))
        set_state(conn, "scenario", scenario)
        pipeline = Pipeline() if counterfactual else default_pipeline()
        end = day_start_ts(total_days + 1)
        skipped: list[str] = []
        for window_start in range(day_start_ts(1), end, SEED_WINDOW_SECONDS):
            window_end = window_start + SEED_WINDOW_SECONDS
            run_window(ctx, pipeline, window_start, window_end)
            # Decisions made during a window change the plant from the next window on.
            if not counterfactual:
                skipped += apply_scripted_decisions(ctx, window_start, window_end)
        clock = SimClock(conn)
        clock.set_now(end)
        clock.set_mode("story")
        learned = LearnedModels(anomaly_models=ctx.anomaly_models, healthy_refs=ctx.healthy_refs)
    # Fold the write-ahead log into the main file so a plain file copy is complete.
    with engine.connect() as conn:
        conn.exec_driver_sql("PRAGMA wal_checkpoint(TRUNCATE)")
    engine.dispose()
    return total_days, skipped, learned


def _delete_shifts_ending_after(conn: Connection, table: Table, ts: int) -> None:
    for shift_date, shift in conn.execute(select(table.c.date, table.c.shift).distinct()).all():
        if shift_bounds(ShiftKey(date.fromisoformat(shift_date), shift))[1] > ts:
            conn.execute(delete(table).where(table.c.date == shift_date, table.c.shift == shift))


def _remove_database(path: Path) -> None:
    for suffix in ("", "-wal", "-shm"):
        path.with_name(path.name + suffix).unlink(missing_ok=True)
