"""Request dependencies and the lifecycle of the runtime database."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from sqlalchemy import Connection, Engine

from urjanetra.api.errors import ApiError
from urjanetra.runtime.learned import load_learned
from urjanetra.runtime.pipeline import RuntimeContext, load_context
from urjanetra.runtime.story import RUNTIME_FILE, STORY_FILE, reset_runtime
from urjanetra.settings import Settings
from urjanetra.store.db import make_engine

NOT_SEEDED = "The demo data has not been created yet. Run `urjanetra seed` and restart the server."


def open_database(app: FastAPI) -> None:
    """Open runtime.sqlite, creating it from the seeded story the first time."""
    settings: Settings = app.state.settings
    runtime = settings.data_dir / RUNTIME_FILE
    if not runtime.exists() and (settings.data_dir / STORY_FILE).exists():
        reset_runtime(settings.data_dir)
    app.state.engine = make_engine(runtime) if runtime.exists() else None


def close_database(app: FastAPI) -> None:
    # Pooled connections hold the file open, which blocks replacing it on Windows.
    engine: Engine | None = app.state.engine
    if engine is not None:
        engine.dispose()
    app.state.engine = None


def get_engine(request: Request) -> Engine:
    engine: Engine | None = request.app.state.engine
    if engine is None:
        raise ApiError(503, NOT_SEEDED)
    return engine


def get_conn(engine: Annotated[Engine, Depends(get_engine)]) -> Iterator[Connection]:
    """One transaction per request: committed on success, rolled back on any error."""
    with engine.begin() as conn:
        yield conn


def restore_learned_models(app: FastAPI) -> None:
    """Go back to the models the seed saved, as the story is restored as seeded."""
    settings: Settings = app.state.settings
    learned = load_learned(settings.data_dir)
    app.state.anomaly_models = learned.anomaly_models
    app.state.healthy_refs = learned.healthy_refs


# The "function" scope ends a dependency before the answer is sent. FastAPI's default ends it after,
# so the dashboard, which loads its lists again as soon as it has the answer, could still read the
# state from before the commit and keep showing it.
Conn = Annotated[Connection, Depends(get_conn, scope="function")]


def get_context(request: Request, conn: Conn) -> Iterator[RuntimeContext]:
    """The runtime context for one request.

    The models learned from days 1-28 are handed on from request to request. A fresh context
    learns them again, and training the anomaly forests takes seconds on the hosted server,
    which made every step forward in Live mode slow. A request that changes what they were
    learned from (a branch inside the learning phase) clears them on its context, and a reset
    brings back the ones the seed saved.
    """
    state = request.app.state
    try:
        ctx = load_context(conn, state.alert_channel)
    except RuntimeError as error:
        raise ApiError(503, NOT_SEEDED) from error
    ctx.anomaly_models = state.anomaly_models
    ctx.healthy_refs = state.healthy_refs
    yield ctx
    # Only a request that succeeded gets here, so a rolled-back one hands nothing on.
    state.anomaly_models = ctx.anomaly_models
    state.healthy_refs = ctx.healthy_refs


Context = Annotated[RuntimeContext, Depends(get_context, scope="function")]
