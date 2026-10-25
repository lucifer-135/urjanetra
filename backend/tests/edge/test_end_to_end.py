"""The edge path end to end, against the Docker Compose stack in `deploy/compose.yaml`.

Start the stack first with `docker compose -f deploy/compose.yaml up -d`. The test listens to the
broker as the backend does, stops the broker for about two simulated minutes, starts it again and
checks that ten consecutive minutes all arrive, each exactly once.
"""

import socket
import subprocess
import time
from collections.abc import Callable
from pathlib import Path

import pytest
from sqlalchemy import Engine, func, select

from urjanetra.domain.config import load_plant_config
from urjanetra.ingest.mqtt_subscriber import MqttSubscriber
from urjanetra.store.db import create_schema, load_reference_data, make_engine
from urjanetra.store.tables import reading_1min

pytestmark = pytest.mark.integration

COMPOSE_FILE = Path(__file__).resolve().parents[3] / "deploy" / "compose.yaml"
BROKER = ("127.0.0.1", 1883)
# One simulated minute takes this long in the Compose stack (PLANT_MINUTE_SECONDS).
MINUTE_SECONDS = 2.0
# Seven metered channels and MISC, which ingestion derives from them.
ROWS_PER_MINUTE = 8


def broker_reachable() -> bool:
    try:
        with socket.create_connection(BROKER, timeout=1):
            return True
    except OSError:
        return False


def compose(*args: str) -> None:
    subprocess.run(
        ["docker", "compose", "-f", str(COMPOSE_FILE), *args], check=True, capture_output=True
    )


def rows_by_minute(engine: Engine) -> dict[int, int]:
    with engine.connect() as conn:
        rows = conn.execute(
            select(reading_1min.c.ts, func.count()).group_by(reading_1min.c.ts)
        ).all()
    return {ts: count for ts, count in rows}


def wait_until(condition: Callable[[], bool], timeout_s: float) -> None:
    deadline = time.monotonic() + timeout_s
    while not condition():
        if time.monotonic() > deadline:
            raise TimeoutError(f"still waiting after {timeout_s:.0f} s")
        time.sleep(0.5)


def test_end_to_end(tmp_path: Path) -> None:
    if not broker_reachable():
        pytest.skip("start the stack first: docker compose -f deploy/compose.yaml up -d")
    engine = make_engine(tmp_path / "store.sqlite")
    create_schema(engine)
    with engine.begin() as conn:
        load_reference_data(conn, load_plant_config())
    # A new session each run, so batches queued for an earlier run are not mixed in.
    subscriber = MqttSubscriber(
        "mqtt://127.0.0.1:1883", lambda: engine, client_id=f"urjanetra-e2e-{time.time_ns()}"
    )
    subscriber.start()
    try:
        wait_until(lambda: len(rows_by_minute(engine)) >= 3, timeout_s=60)
        first = min(rows_by_minute(engine))
        compose("stop", "mosquitto")
        time.sleep(2 * MINUTE_SECONDS + 1)
        compose("start", "mosquitto")
        expected = [first + minute * 60 for minute in range(10)]
        wait_until(lambda: set(expected) <= set(rows_by_minute(engine)), timeout_s=90)
    finally:
        compose("start", "mosquitto")
        subscriber.stop()

    stored = rows_by_minute(engine)
    assert [stored[ts] for ts in expected] == [ROWS_PER_MINUTE] * 10
