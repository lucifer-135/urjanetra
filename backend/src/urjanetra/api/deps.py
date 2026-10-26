"""Request dependencies and the lifecycle of the runtime database."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from sqlalchemy import Connection, Engine

from urjanetra.api.errors import ApiError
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


def get_context(request: Request, conn: Annotated[Connection, Depends(get_conn)]) -> RuntimeContext:
    try:
        return load_context(conn, request.app.state.alert_channel)
    except RuntimeError as error:
        raise ApiError(503, NOT_SEEDED) from error


Conn = Annotated[Connection, Depends(get_conn)]
Context = Annotated[RuntimeContext, Depends(get_context)]
