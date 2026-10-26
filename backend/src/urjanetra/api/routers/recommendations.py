"""Recommendations: the list, the detail, and the supervisor's and operator's decisions."""

import json

from fastapi import APIRouter
from sqlalchemy import Connection, select

from urjanetra.api.deps import Conn, Context
from urjanetra.api.errors import ERROR_RESPONSES, ApiError
from urjanetra.api.routers.audit import audit_event
from urjanetra.api.schemas import (
    ConstraintReportInfo,
    DecisionRequest,
    DoneRequest,
    RecommendationDetail,
    RecommendationInfo,
    RecStatusName,
)
from urjanetra.runtime.clock import SimClock
from urjanetra.store.tables import event_log, recommendation
from urjanetra.workflow.alerts import send_alerts
from urjanetra.workflow.catalogue import ActionSpec, load_catalogue
from urjanetra.workflow.decisions import (
    Actor,
    InvalidTransition,
    ReasonRequired,
    current_params,
    decide,
    mark_done,
    status_as_of,
)

router = APIRouter(
    prefix="/api/recommendations", tags=["recommendations"], responses=ERROR_RESPONSES
)

NEEDS_LIVE_MODE = (
    "Decisions change the plant, so they need Live mode. Switch to Live mode to decide."
)


@router.get("", response_model=list[RecommendationInfo])
def list_recommendations(
    conn: Conn, status: RecStatusName | None = None, as_of: int | None = None
) -> list[RecommendationInfo]:
    """Recommendations created by the sim clock (or `as_of`), newest first."""
    until = as_of if as_of is not None else SimClock(conn).now()
    catalogue = load_catalogue()
    rows = conn.execute(
        select(recommendation)
        .where(recommendation.c.created_ts <= until)
        .order_by(recommendation.c.created_ts.desc(), recommendation.c.id.desc())
    ).mappings()
    infos = [_info(conn, dict(row), catalogue, until) for row in rows]
    return [info for info in infos if status is None or info.status == status]


@router.get("/{rec_id}", response_model=RecommendationDetail)
def get_recommendation(conn: Conn, rec_id: int, as_of: int | None = None) -> RecommendationDetail:
    until = as_of if as_of is not None else SimClock(conn).now()
    row = _row(conn, rec_id, until)
    info = _info(conn, row, load_catalogue(), until)
    history = conn.execute(
        select(event_log)
        .where(
            event_log.c.entity_type == "recommendation",
            event_log.c.entity_id == rec_id,
            event_log.c.ts_sim <= until,
        )
        .order_by(event_log.c.ts_sim, event_log.c.id)
    ).mappings()
    events = [audit_event(dict(event)) for event in history]
    evidence: dict[str, float] = {}
    for event in events:
        evidence = _floats(event.payload.get("evidence"), evidence)
    report = json.loads(str(row["constraint_report_json"]))
    return RecommendationDetail(
        **info.model_dump(),
        params=current_params(conn, rec_id),
        evidence=evidence,
        constraint_report=ConstraintReportInfo.model_validate(report),
        history=events,
    )


@router.post("/{rec_id}/decision", response_model=RecommendationInfo)
def post_decision(rec_id: int, request: DecisionRequest, ctx: Context) -> RecommendationInfo:
    """The supervisor approves, rejects (with a reason) or postpones, at the sim clock."""
    clock = _live_clock(ctx.conn)
    row = _row(ctx.conn, rec_id, clock)
    actor = Actor(role="supervisor", name=request.name)
    try:
        decide(ctx.conn, rec_id, request.decision, actor, clock, request.reason)
    except InvalidTransition as error:
        raise ApiError(409, str(error)) from error
    except ReasonRequired as error:
        raise ApiError(422, str(error)) from error
    # An approval sends the operator the instruction straight away.
    send_alerts(ctx.conn, clock, ctx.alert_channel)
    return _info(ctx.conn, row, ctx.catalogue, clock)


@router.post("/{rec_id}/done", response_model=RecommendationInfo)
def post_done(rec_id: int, request: DoneRequest, ctx: Context) -> RecommendationInfo:
    """The operator has done the work, at the sim clock."""
    clock = _live_clock(ctx.conn)
    row = _row(ctx.conn, rec_id, clock)
    try:
        mark_done(ctx.conn, rec_id, Actor(role="operator", name=request.name), clock)
    except InvalidTransition as error:
        raise ApiError(409, str(error)) from error
    return _info(ctx.conn, row, ctx.catalogue, clock)


def _live_clock(conn: Connection) -> int:
    clock = SimClock(conn)
    if clock.mode() != "live":
        raise ApiError(409, NEEDS_LIVE_MODE)
    return clock.now()


def _row(conn: Connection, rec_id: int, until: int) -> dict[str, object]:
    row = (
        conn.execute(
            select(recommendation).where(
                recommendation.c.id == rec_id, recommendation.c.created_ts <= until
            )
        )
        .mappings()
        .first()
    )
    if row is None:
        raise ApiError(404, f"There is no recommendation {rec_id}.")
    return dict(row)


def _info(
    conn: Connection, row: dict[str, object], catalogue: dict[str, ActionSpec], until: int
) -> RecommendationInfo:
    rec_id = int(str(row["id"]))
    code = str(row["action_code"])
    return RecommendationInfo.model_validate(
        {
            **{key: row[key] for key in RecommendationInfo.model_fields if key in row},
            "title": catalogue[code].title,
            "status": status_as_of(conn, rec_id, until).value,
        }
    )


def _floats(value: object, fallback: dict[str, float]) -> dict[str, float]:
    if not isinstance(value, dict):
        return fallback
    return {str(name): float(number) for name, number in value.items()}
