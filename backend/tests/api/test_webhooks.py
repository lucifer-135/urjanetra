import hashlib
import hmac
import json
import shutil
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from urjanetra.api.app import create_app
from urjanetra.domain.config import load_plant_config
from urjanetra.domain.time import day_start_ts
from urjanetra.settings import Settings
from urjanetra.store.db import make_engine
from urjanetra.workflow.alerts import AlertRecord, DeliveryResult, create_alert
from urjanetra.workflow.catalogue import load_catalogue
from urjanetra.workflow.constraints import ConstraintContext
from urjanetra.workflow.recommend import Finding, recommend

WEBHOOK = "/api/webhooks/whatsapp"
KAPSO_WEBHOOK = "/api/webhooks/kapso"
APP_SECRET = "test-app-secret"
KAPSO_SECRET = "test-webhook-secret"
VERIFY_TOKEN = "test-verify-token"
SUPERVISOR = "+919800000001"
# Day 2 of the short test seed, before its clock at the end of the day.
PROPOSED_TS = day_start_ts(2) + 12 * 3600


class RecordingChannel:
    """Stands in for the Cloud API, so nothing is sent while a test runs."""

    name = "whatsapp"

    def __init__(self) -> None:
        self.alerts: list[AlertRecord] = []
        self.texts: list[tuple[str, str]] = []

    def send(self, alert: AlertRecord) -> DeliveryResult:
        self.alerts.append(alert)
        return DeliveryResult(True, self.name, "Recorded by the test.")

    def send_text(self, number: str, body: str) -> DeliveryResult:
        self.texts.append((number, body))
        return DeliveryResult(True, self.name, "Recorded by the test.")


@dataclass
class Demo:
    client: TestClient
    channel: RecordingChannel
    data_dir: Path


def run_demo(data_dir: Path, seeded_story: Path, settings: Settings) -> Iterator[Demo]:
    shutil.copyfile(seeded_story, data_dir / "story.sqlite")
    app: FastAPI = create_app(settings)
    channel = RecordingChannel()
    with TestClient(app) as client:
        app.state.alert_channel = channel
        yield Demo(client, channel, data_dir)


@pytest.fixture
def demo(tmp_path: Path, seeded_story: Path) -> Iterator[Demo]:
    settings = Settings(
        data_dir=tmp_path,
        frontend_dist=tmp_path / "no-frontend",
        alert_channel="whatsapp",
        whatsapp_access_token="test-access-token",
        whatsapp_phone_number_id="106540352242922",
        whatsapp_app_secret=APP_SECRET,
        whatsapp_verify_token=VERIFY_TOKEN,
        alert_test_recipients=f"supervisor={SUPERVISOR}",
    )
    yield from run_demo(tmp_path, seeded_story, settings)


@pytest.fixture
def kapso_demo(tmp_path: Path, seeded_story: Path) -> Iterator[Demo]:
    settings = Settings(
        data_dir=tmp_path,
        frontend_dist=tmp_path / "no-frontend",
        alert_channel="kapso",
        kapso_api_key="test-kapso-key",
        kapso_phone_number_id="106540352242922",
        kapso_webhook_secret=KAPSO_SECRET,
        alert_test_recipients=f"supervisor={SUPERVISOR}",
    )
    yield from run_demo(tmp_path, seeded_story, settings)


def approval_alert(data_dir: Path, action: str = "A3") -> int:
    """A furnace practice recommendation, with the supervisor's message asking to approve it.

    A3 sets a holding-time target; A4 keeps the lid closed. One finding per action, because an
    open recommendation for the same action is updated rather than repeated.
    """
    finding = Finding(
        action_code=action,
        target=None,
        source_type="waste_event",
        source_id=1,
        params={"hold_target_min": 15.0} if action == "A3" else {},
        expected_kwh_per_day=400.0,
        expected_inr_per_day=3000.0,
        evidence={"mean_hold_min": 30.0},
    )
    context = ConstraintContext(
        plant=load_plant_config(), now_ts=PROPOSED_TS, furnace_last_on_ts={}, plan_kw_by_slot=None
    )
    engine = make_engine(data_dir / "runtime.sqlite")
    with engine.begin() as conn:
        [rec_id] = recommend(conn, [finding], load_catalogue(), context, PROPOSED_TS)
        create_alert(
            conn,
            alert_type="recommendation_for_approval",
            recipient_role="supervisor",
            values={
                "action": action,
                "machine": "PLANT",
                "kwh_per_day": 400.0,
                "inr_per_day": 3000.0,
            },
            ts=PROPOSED_TS,
            recommendation_id=rec_id,
        )
    engine.dispose()
    return rec_id


def incoming(number: str, body: str, message_id: str = "wamid.IN1") -> bytes:
    """A Cloud API notification of one text message, as Meta posts it."""
    message = {"from": number.lstrip("+"), "id": message_id, "type": "text", "text": {"body": body}}
    value = {"messaging_product": "whatsapp", "messages": [message]}
    payload = {
        "object": "whatsapp_business_account",
        "entry": [{"id": "WABA", "changes": [{"field": "messages", "value": value}]}],
    }
    return json.dumps(payload).encode("utf-8")


def post_signed(client: TestClient, body: bytes) -> int:
    signature = hmac.new(APP_SECRET.encode("utf-8"), body, hashlib.sha256).hexdigest()
    headers = {"X-Hub-Signature-256": f"sha256={signature}", "Content-Type": "application/json"}
    return client.post(WEBHOOK, content=body, headers=headers).status_code


def rec_status(client: TestClient, rec_id: int) -> str:
    status: str = client.get(f"/api/recommendations/{rec_id}").json()["status"]
    return status


def alert_about(client: TestClient, rec_id: int) -> dict[str, object]:
    alerts = client.get("/api/alerts").json()
    return next(
        a
        for a in alerts
        if a["recommendation_id"] == rec_id and a["alert_type"] == "recommendation_for_approval"
    )


def test_meta_subscription_check(demo: Demo) -> None:
    query = {"hub.mode": "subscribe", "hub.challenge": "1158201444"}

    accepted = demo.client.get(WEBHOOK, params={**query, "hub.verify_token": VERIFY_TOKEN})
    refused = demo.client.get(WEBHOOK, params={**query, "hub.verify_token": "guess"})

    assert (accepted.status_code, accepted.text) == (200, "1158201444")
    assert refused.status_code == 403


def test_invalid_signature_is_refused(demo: Demo) -> None:
    body = incoming(SUPERVISOR, "1")

    response = demo.client.post(
        WEBHOOK, content=body, headers={"X-Hub-Signature-256": "sha256=forged"}
    )

    assert response.status_code == 403


def test_reply_1_approves_the_linked_recommendation(demo: Demo) -> None:
    demo.client.post("/api/sim/mode", json={"mode": "live"})
    rec_id = approval_alert(demo.data_dir)

    status = post_signed(demo.client, incoming(SUPERVISOR, " 1 "))

    assert status == 200
    assert rec_status(demo.client, rec_id) == "approved"
    assert demo.channel.texts == [
        (SUPERVISOR, "Approved. The operator has been sent the instruction.")
    ]


def test_an_alert_shows_a_decision_made_on_the_dashboard(demo: Demo) -> None:
    demo.client.post("/api/sim/mode", json={"mode": "live"})
    rec_id = approval_alert(demo.data_dir)

    waiting = alert_about(demo.client, rec_id)
    demo.client.post(
        f"/api/recommendations/{rec_id}/decision",
        json={"decision": "approve", "name": "Supervisor"},
    )
    decided = alert_about(demo.client, rec_id)

    assert waiting["recommendation_status"] == "proposed"
    # Nobody replied to the message, but it no longer waits for an answer.
    assert (decided["recommendation_status"], decided["reply_code"]) == ("approved", None)


def test_a_redelivered_message_is_used_once(demo: Demo) -> None:
    demo.client.post("/api/sim/mode", json={"mode": "live"})
    older = approval_alert(demo.data_dir, "A3")
    newer = approval_alert(demo.data_dir, "A4")

    post_signed(demo.client, incoming(SUPERVISOR, "1", message_id="wamid.SAME"))
    post_signed(demo.client, incoming(SUPERVISOR, "1", message_id="wamid.SAME"))

    # The reply answers the newest message; Meta's retry must not also approve the older one.
    assert rec_status(demo.client, newer) == "approved"
    assert rec_status(demo.client, older) == "proposed"
    assert len(demo.channel.texts) == 1


def test_a_number_that_is_not_a_test_recipient_changes_nothing(demo: Demo) -> None:
    demo.client.post("/api/sim/mode", json={"mode": "live"})
    rec_id = approval_alert(demo.data_dir)

    status = post_signed(demo.client, incoming("+919811111111", "1"))

    assert status == 200
    assert rec_status(demo.client, rec_id) == "proposed"
    assert demo.channel.texts == []


def kapso_event(number: str, body: str, message_id: str = "wamid.IN1") -> bytes:
    """A whatsapp.message.received event (payload v2), as Kapso posts it once it has stored the
    message. Kapso has been seen to write the conversation's number without the plus sign."""
    payload = {
        "message": {
            "id": message_id,
            "timestamp": "1793029191",
            "type": "text",
            "text": {"body": body},
            "kapso": {"direction": "inbound", "status": "received"},
        },
        "conversation": {"id": "conv-1", "phone_number": number, "status": "active"},
        "is_new_conversation": True,
        "phone_number_id": "106540352242922",
    }
    return json.dumps(payload).encode("utf-8")


def post_kapso(
    client: TestClient,
    body: bytes,
    secret: str = KAPSO_SECRET,
    event: str = "whatsapp.message.received",
) -> int:
    """Kapso signs each event with the webhook's own secret and names it in a header."""
    signature = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    headers = {
        "X-Webhook-Signature": signature,
        "X-Webhook-Event": event,
        "Content-Type": "application/json",
    }
    return client.post(KAPSO_WEBHOOK, content=body, headers=headers).status_code


def test_kapso_reply_1_approves_the_linked_recommendation(kapso_demo: Demo) -> None:
    kapso_demo.client.post("/api/sim/mode", json={"mode": "live"})
    rec_id = approval_alert(kapso_demo.data_dir)

    status = post_kapso(kapso_demo.client, kapso_event(SUPERVISOR.lstrip("+"), "1"))

    assert status == 200
    assert rec_status(kapso_demo.client, rec_id) == "approved"
    assert kapso_demo.channel.texts == [
        (SUPERVISOR, "Approved. The operator has been sent the instruction.")
    ]


def test_kapso_refuses_another_signature(kapso_demo: Demo) -> None:
    kapso_demo.client.post("/api/sim/mode", json={"mode": "live"})
    rec_id = approval_alert(kapso_demo.data_dir)
    body = kapso_event(SUPERVISOR, "1")

    forged = post_kapso(kapso_demo.client, body, secret="guess")
    signed_for_meta = kapso_demo.client.post(
        KAPSO_WEBHOOK,
        content=body,
        headers={
            "X-Hub-Signature-256": "sha256="
            + hmac.new(APP_SECRET.encode("utf-8"), body, hashlib.sha256).hexdigest()
        },
    ).status_code

    assert (forged, signed_for_meta) == (403, 403)
    assert rec_status(kapso_demo.client, rec_id) == "proposed"


def test_kapso_events_other_than_a_received_message_are_ignored(kapso_demo: Demo) -> None:
    kapso_demo.client.post("/api/sim/mode", json={"mode": "live"})
    rec_id = approval_alert(kapso_demo.data_dir)

    status = post_kapso(
        kapso_demo.client, kapso_event(SUPERVISOR, "1"), event="whatsapp.message.delivered"
    )

    assert status == 200
    assert rec_status(kapso_demo.client, rec_id) == "proposed"
    assert kapso_demo.channel.texts == []


def test_each_provider_listens_only_on_its_own_address(demo: Demo) -> None:
    # With Meta's channel switched on, nothing arriving at Kapso's address is used.
    assert post_kapso(demo.client, kapso_event(SUPERVISOR, "1")) == 404
