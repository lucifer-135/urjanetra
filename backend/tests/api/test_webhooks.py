import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from twilio.request_validator import RequestValidator

from urjanetra.api.app import create_app
from urjanetra.domain.config import load_plant_config
from urjanetra.domain.time import day_start_ts
from urjanetra.settings import Settings
from urjanetra.store.db import make_engine
from urjanetra.workflow.alerts import AlertRecord, DeliveryResult, create_alert
from urjanetra.workflow.catalogue import load_catalogue
from urjanetra.workflow.constraints import ConstraintContext
from urjanetra.workflow.recommend import Finding, recommend

PUBLIC_URL = "https://urjanetra.example"
WEBHOOK = "/api/webhooks/twilio"
TOKEN = "test-auth-token"
SUPERVISOR = "+919800000001"
# Day 2 of the short test seed, before its clock at the end of the day.
PROPOSED_TS = day_start_ts(2) + 12 * 3600


class RecordingChannel:
    """Stands in for Twilio, so replies that trigger new alerts send nothing."""

    name = "twilio"

    def __init__(self) -> None:
        self.sent: list[AlertRecord] = []

    def send(self, alert: AlertRecord) -> DeliveryResult:
        self.sent.append(alert)
        return DeliveryResult(True, self.name, "Recorded by the test.")


@pytest.fixture
def client(tmp_path: Path, seeded_story: Path) -> Iterator[TestClient]:
    shutil.copyfile(seeded_story, tmp_path / "story.sqlite")
    settings = Settings(
        data_dir=tmp_path,
        frontend_dist=tmp_path / "no-frontend",
        alert_channel="twilio",
        twilio_account_sid="AC_TEST",
        twilio_auth_token=TOKEN,
        twilio_whatsapp_from="whatsapp:+14155238886",
        alert_test_recipients=f"supervisor={SUPERVISOR}",
        public_url=PUBLIC_URL,
    )
    app = create_app(settings)
    with TestClient(app) as test_client:
        app.state.alert_channel = RecordingChannel()
        yield test_client


def approval_alert(data_dir: Path) -> tuple[int, int]:
    """A furnace holding-time recommendation and the supervisor's message asking to approve it."""
    finding = Finding(
        action_code="A3",
        target=None,
        source_type="waste_event",
        source_id=1,
        params={"hold_target_min": 15.0},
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
        alert_id = create_alert(
            conn,
            alert_type="recommendation_for_approval",
            recipient_role="supervisor",
            values={
                "action": "A3",
                "machine": "PLANT",
                "kwh_per_day": 400.0,
                "inr_per_day": 3000.0,
            },
            ts=PROPOSED_TS,
            recommendation_id=rec_id,
        )
    engine.dispose()
    return rec_id, alert_id


def reply_from(client: TestClient, number: str, body: str) -> tuple[int, str]:
    params = {"From": f"whatsapp:{number}", "To": "whatsapp:+14155238886", "Body": body}
    signature = RequestValidator(TOKEN).compute_signature(PUBLIC_URL + WEBHOOK, params)
    response = client.post(WEBHOOK, data=params, headers={"X-Twilio-Signature": signature})
    return response.status_code, response.text


def test_invalid_signature_is_refused(client: TestClient) -> None:
    params = {"From": f"whatsapp:{SUPERVISOR}", "Body": "1"}

    response = client.post(WEBHOOK, data=params, headers={"X-Twilio-Signature": "forged"})

    assert response.status_code == 403


def test_reply_1_approves_the_linked_recommendation(client: TestClient, tmp_path: Path) -> None:
    client.post("/api/sim/mode", json={"mode": "live"})
    rec_id, _ = approval_alert(tmp_path)

    status, twiml = reply_from(client, SUPERVISOR, " 1 ")

    assert status == 200
    assert "Approved. The operator has been sent the instruction." in twiml
    assert client.get(f"/api/recommendations/{rec_id}").json()["status"] == "approved"


def test_a_number_that_is_not_a_test_recipient_changes_nothing(
    client: TestClient, tmp_path: Path
) -> None:
    client.post("/api/sim/mode", json={"mode": "live"})
    rec_id, _ = approval_alert(tmp_path)

    status, twiml = reply_from(client, "+919811111111", "1")

    assert status == 200
    assert "not one of the demo's test phones" in twiml
    assert client.get(f"/api/recommendations/{rec_id}").json()["status"] == "proposed"
