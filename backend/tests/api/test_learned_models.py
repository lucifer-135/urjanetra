"""The models learned from days 1-28 are kept between requests, so Live mode does not train them
again on every step (training one forest per channel took seconds on the hosted server)."""

import pandas as pd
from fastapi import FastAPI
from fastapi.testclient import TestClient

from urjanetra.analytics.anomaly import AnomalyModels
from urjanetra.api.deps import Context

LEARNED = AnomalyModels(reference=pd.DataFrame(), channels={})


def add_probe(client: TestClient) -> None:
    """A route that reports whether its request began with the learned models, then learns."""

    app = client.app
    assert isinstance(app, FastAPI)

    @app.get("/api/probe")
    def probe(ctx: Context) -> dict[str, bool]:
        began_with_models = ctx.anomaly_models is LEARNED
        ctx.anomaly_models = LEARNED
        return {"began_with_models": began_with_models}


def test_models_learned_in_one_request_are_ready_for_the_next(client: TestClient) -> None:
    add_probe(client)

    assert client.get("/api/probe").json() == {"began_with_models": False}
    assert client.get("/api/probe").json() == {"began_with_models": True}


def test_a_reset_forgets_them(client: TestClient) -> None:
    add_probe(client)
    client.get("/api/probe")

    client.post("/api/sim/reset")

    assert client.get("/api/probe").json() == {"began_with_models": False}


def test_branching_inside_the_learning_phase_forgets_them(client: TestClient) -> None:
    # Live mode from day 2 re-simulates days 1-28, so the models would be fitted to other data.
    add_probe(client)
    client.get("/api/probe")

    client.post("/api/sim/mode", json={"mode": "live"})

    assert client.get("/api/probe").json() == {"began_with_models": False}
