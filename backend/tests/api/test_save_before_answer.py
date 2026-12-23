"""A change must be saved before its answer is sent.

The dashboard loads its lists again as soon as it has the answer to a decision or a reply. If the
change were saved after the answer, that load could still find the old state and keep showing it.
"""

from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.types import Message, Receive, Scope, Send

from urjanetra.runtime.clock import SimClock


class ClockWhenAnswered:
    """Passes requests on to the app and notes the saved sim clock as each answer starts.

    TestClient returns only once the whole request is finished, so a test that simply reads after
    a write cannot see a late save.
    """

    def __init__(self, app: FastAPI) -> None:
        self.app = app
        self.saved_clock: int | None = None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        async def note_and_send(message: Message) -> None:
            if message["type"] == "http.response.start":
                with self.app.state.engine.connect() as conn:
                    self.saved_clock = SimClock(conn).now()
            await send(message)

        await self.app(scope, receive, note_and_send)


def test_a_change_is_saved_before_its_answer_is_sent(client: TestClient) -> None:
    before = client.get("/api/sim").json()["now_ts"]
    assert isinstance(client.app, FastAPI)
    watched = ClockWhenAnswered(client.app)

    answer = TestClient(watched).post("/api/sim/seek", json={"day": 1, "time": "06:00"})

    assert answer.status_code == 200
    assert answer.json()["now_ts"] != before
    assert watched.saved_clock == answer.json()["now_ts"]
