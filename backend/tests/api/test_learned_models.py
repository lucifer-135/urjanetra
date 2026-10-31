"""The models learned from days 1-28 are kept between requests, so Live mode does not train them
again on every step (training one forest per channel took seconds on the hosted server)."""

import shutil
from collections.abc import Iterator
from pathlib import Path

import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from urjanetra.analytics.anomaly import AnomalyModels
from urjanetra.api.app import create_app
from urjanetra.api.deps import Context
from urjanetra.runtime.learned import LearnedModels, save_learned
from urjanetra.settings import Settings

LEARNED = AnomalyModels(reference=pd.DataFrame(), channels={})


def add_probe(client: TestClient) -> None:
    """A route that reports which models its request began with, then learns its own."""
    app = client.app
    assert isinstance(app, FastAPI)

    @app.get("/api/probe")
    def probe(ctx: Context) -> str:
        models = ctx.anomaly_models
        ctx.anomaly_models = LEARNED
        if models is None:
            return "none"
        # The saved models come back from the file as a copy.
        return "learned in a request" if models is LEARNED else "saved by the seed"


@pytest.fixture
def client_with_saved_models(tmp_path: Path, seeded_story: Path) -> Iterator[TestClient]:
    """A server whose seeded story came with models saved from days 1-28."""
    shutil.copyfile(seeded_story, tmp_path / "story.sqlite")
    save_learned(tmp_path, LearnedModels(anomaly_models=LEARNED, healthy_refs={}))
    app = create_app(Settings(data_dir=tmp_path, frontend_dist=tmp_path / "no-frontend"))
    with TestClient(app) as test_client:
        add_probe(test_client)
        yield test_client


def test_models_learned_in_one_request_are_ready_for_the_next(client: TestClient) -> None:
    add_probe(client)

    assert client.get("/api/probe").json() == "none"
    assert client.get("/api/probe").json() == "learned in a request"


def test_a_reset_forgets_them(client: TestClient) -> None:
    add_probe(client)
    client.get("/api/probe")

    client.post("/api/sim/reset")

    assert client.get("/api/probe").json() == "none"


def test_branching_inside_the_learning_phase_forgets_them(client: TestClient) -> None:
    # Live mode from day 2 re-simulates days 1-28, so the models would be fitted to other data.
    add_probe(client)
    client.get("/api/probe")

    client.post("/api/sim/mode", json={"mode": "live"})

    assert client.get("/api/probe").json() == "none"


def test_the_models_saved_by_the_seed_are_ready_from_the_first_request(
    client_with_saved_models: TestClient,
) -> None:
    assert client_with_saved_models.get("/api/probe").json() == "saved by the seed"


def test_a_reset_brings_back_the_saved_models(client_with_saved_models: TestClient) -> None:
    client_with_saved_models.post("/api/sim/mode", json={"mode": "live"})
    assert client_with_saved_models.get("/api/probe").json() == "none"

    client_with_saved_models.post("/api/sim/reset")

    assert client_with_saved_models.get("/api/probe").json() == "saved by the seed"
