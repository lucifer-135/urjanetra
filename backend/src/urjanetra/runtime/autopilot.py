"""The scripted supervisor and operator of the demo story (PRD.md section 5).

While seeding, the autopilot applies each `scripted_decisions` step of the scenario through the
same decide and mark_done calls the dashboard uses. A step acts on the latest recommendation for
its action and target that can take the step at that time.
"""

from sqlalchemy import Connection, select

from urjanetra.domain.time import day_index, day_start_ts, is_working_day, minutes_since_midnight
from urjanetra.runtime.pipeline import RuntimeContext
from urjanetra.sim.scenario import ScriptedDecision
from urjanetra.store.tables import recommendation
from urjanetra.workflow.constraints import constraint_context
from urjanetra.workflow.decisions import Actor, RecStatus, decide, mark_done, status_as_of
from urjanetra.workflow.recommend import Finding, recommend

SUPERVISOR = Actor(role="supervisor", name="Supervisor (scripted story)")
OPERATOR = Actor(role="operator", name="Operator (scripted story)")

# The statuses from which each step can be taken.
STEP_STATUSES = {
    "approve": {RecStatus.PROPOSED},
    "later": {RecStatus.PROPOSED},
    "reject": {RecStatus.PROPOSED, RecStatus.INFORMED},
    "done": {RecStatus.APPROVED, RecStatus.INFORMED},
}


def apply_scripted_decisions(ctx: RuntimeContext, start_ts: int, end_ts: int) -> list[str]:
    """Apply the steps due in [start_ts, end_ts); describe the ones with nothing to act on."""
    steps = list(ctx.scenario.scripted_decisions) + _plan_approvals(ctx, start_ts, end_ts)
    due = sorted(
        (step_ts(step), index, step)
        for index, step in enumerate(steps)
        if start_ts <= step_ts(step) < end_ts
    )
    skipped = []
    for ts, _, step in due:
        rec_id = _find(ctx.conn, step, ts)
        if rec_id is None and step.propose and step.action is not None:
            finding = Finding(
                step.action, step.target, "scenario", None, dict(step.params), 0.0, 0.0
            )
            context = constraint_context(ctx.conn, ctx.plant, ts)
            [rec_id] = recommend(ctx.conn, [finding], ctx.catalogue, context, ts)
        if rec_id is None:
            skipped.append(_describe(step))
            continue
        if step.step == "done":
            mark_done(ctx.conn, rec_id, OPERATOR, ts, ts_wall=ts)
        else:
            decide(
                ctx.conn,
                rec_id,
                step.step,
                SUPERVISOR,
                ts,
                step.reason,
                params=dict(step.params) or None,
                ts_wall=ts,
            )
    return skipped


def _plan_approvals(ctx: RuntimeContext, start_ts: int, end_ts: int) -> list[ScriptedDecision]:
    """The supervisor approves each next-day melting plan (A6) from the scenario's first day."""
    approval = ctx.scenario.daily_plan_approval
    days = range(max(approval.from_day, day_index(start_ts)), day_index(end_ts - 1) + 1)
    return [
        ScriptedDecision(day=day, time=approval.time, step="approve", action="A6")
        for day in days
        if is_working_day(day)
    ]


def step_ts(step: ScriptedDecision) -> int:
    return day_start_ts(step.day) + minutes_since_midnight(step.time) * 60


def _find(conn: Connection, step: ScriptedDecision, ts: int) -> int | None:
    query = select(recommendation.c.id).where(recommendation.c.created_ts <= ts)
    if step.action is not None:
        query = query.where(recommendation.c.action_code == step.action)
        query = query.where(
            recommendation.c.target.is_(None)
            if step.target is None
            else recommendation.c.target == step.target
        )
    elif step.target is not None:
        query = query.where(recommendation.c.target == step.target)
    for (rec_id,) in conn.execute(query.order_by(recommendation.c.id.desc())):
        if status_as_of(conn, rec_id, ts) in STEP_STATUSES[step.step]:
            return int(rec_id)
    return None


def _describe(step: ScriptedDecision) -> str:
    what = " ".join(part for part in (step.action, step.target) if part)
    return f"day {step.day} {step.time:%H:%M} {step.step} {what}: no recommendation to act on"
