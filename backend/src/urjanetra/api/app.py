"""FastAPI application: the REST API under /api and the built dashboard at /."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from importlib.metadata import version
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

from urjanetra.api.deps import close_database, open_database, restore_learned_models
from urjanetra.api.errors import ApiError, install_error_handlers
from urjanetra.api.routers import (
    alerts,
    audit,
    carbon,
    energy,
    events,
    export,
    heats,
    kpis,
    machines,
    mv,
    plant,
    recommendations,
    schedule,
    sim,
    upgrades,
    webhooks,
)
from urjanetra.api.routers.webhooks import SeenMessages
from urjanetra.api.schemas import HealthResponse
from urjanetra.ingest.mqtt_subscriber import MqttSubscriber
from urjanetra.runtime.story import STORY_FILE, restore_runtime
from urjanetra.settings import Settings
from urjanetra.workflow.channels import alert_channel

# backend/src/urjanetra/api/app.py -> repository root -> frontend/dist
REPO_FRONTEND_DIST = Path(__file__).resolve().parents[4] / "frontend" / "dist"


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # Every start opens the seeded story at its landing day, so a restarted hosted demo
        # does not keep the last visitor's decisions (ARCHITECTURE.md section 11).
        if (settings.data_dir / STORY_FILE).exists():
            restore_runtime(settings.data_dir)
        open_database(app)
        restore_learned_models(app)
        subscriber = None
        if settings.mqtt_url is not None:
            subscriber = MqttSubscriber(settings.mqtt_url, lambda: app.state.engine)
            subscriber.start()
        yield
        if subscriber is not None:
            subscriber.stop()
        close_database(app)

    app = FastAPI(
        title="UrjaNetra API",
        version=version("urjanetra"),
        openapi_url="/api/openapi.json",
        docs_url="/api/docs",
        redoc_url=None,
        lifespan=lifespan,
    )
    app.state.settings = settings
    # Built once here, so a WhatsApp setting that is missing stops the server at start-up.
    app.state.alert_channel = alert_channel(settings)
    app.state.whatsapp_messages = SeenMessages()
    app.state.engine = None
    # Loaded from the seed's file when the server starts.
    app.state.anomaly_models = None
    app.state.healthy_refs = None
    install_error_handlers(app)

    @app.get("/api/health", response_model=HealthResponse, tags=["health"])
    def health() -> HealthResponse:
        return HealthResponse(status="ok")

    for module in (
        sim,
        plant,
        energy,
        heats,
        kpis,
        events,
        machines,
        recommendations,
        audit,
        alerts,
        schedule,
        mv,
        carbon,
        export,
        upgrades,
        webhooks,
    ):
        app.include_router(module.router)
    _serve_frontend(app, settings.frontend_dist or REPO_FRONTEND_DIST)
    return app


def _serve_frontend(app: FastAPI, dist: Path) -> None:
    """Serve the built single-page app; unknown paths get index.html so client routes work."""
    index = dist / "index.html"
    if not index.exists():
        return
    root = dist.resolve()

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str) -> FileResponse:
        if path == "api" or path.startswith("api/"):
            raise ApiError(404, f"There is no API endpoint at /{path}.")
        candidate = (root / path).resolve()
        # The containment check stops "../" paths from reading files outside the build.
        if path and candidate.is_file() and candidate.is_relative_to(root):
            return FileResponse(candidate)
        return FileResponse(index)
