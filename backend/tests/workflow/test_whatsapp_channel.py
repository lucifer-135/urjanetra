import io
import urllib.error
from collections.abc import Mapping
from email.message import Message

import pytest

from urjanetra.settings import Settings
from urjanetra.workflow.alerts import AlertRecord, MockChannel
from urjanetra.workflow.channels import alert_channel
from urjanetra.workflow.channels.whatsapp import KapsoChannel, WhatsAppChannel, parse_recipients

PHONE_NUMBER_ID = "106540352242922"
SUPERVISOR = "+919800000001"
OPERATOR = "+919800000002"


class FakeGraphApi:
    """Stands in for Meta's Graph API: records each request, or fails with Meta's error."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.requests: list[tuple[str, Mapping[str, str], Mapping[str, object]]] = []

    def post(
        self, url: str, headers: Mapping[str, str], payload: Mapping[str, object]
    ) -> Mapping[str, object]:
        if self.error is not None:
            raise self.error
        self.requests.append((url, headers, payload))
        return {"messaging_product": "whatsapp", "messages": [{"id": "wamid.TEST1"}]}


def whatsapp_settings() -> Settings:
    return Settings(
        alert_channel="whatsapp",
        whatsapp_access_token="test-access-token",
        whatsapp_phone_number_id=PHONE_NUMBER_ID,
        whatsapp_app_secret="test-app-secret",
        whatsapp_verify_token="test-verify-token",
        alert_test_recipients=f"supervisor={SUPERVISOR}, operator={OPERATOR}",
    )


def kapso_settings() -> Settings:
    return Settings(
        alert_channel="kapso",
        kapso_api_key="test-kapso-key",
        kapso_phone_number_id=PHONE_NUMBER_ID,
        kapso_webhook_secret="test-webhook-secret",
        alert_test_recipients=f"supervisor={SUPERVISOR}",
    )


def record(alert_id: int, role: str) -> AlertRecord:
    return AlertRecord(alert_id, "recommendation_for_approval", role, "en", "Reply 1 to approve.")


def test_alerts_use_the_mock_channel_when_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("URJANETRA_ALERT_CHANNEL", raising=False)

    assert isinstance(alert_channel(Settings()), MockChannel)


def test_outbound_messages_go_only_to_test_recipients() -> None:
    api = FakeGraphApi()
    channel = WhatsAppChannel(whatsapp_settings(), post=api.post)

    to_supervisor = channel.send(record(1, "supervisor"))
    to_owner = channel.send(record(2, "owner"))
    to_stranger = channel.send_text("+919811111111", "Hello")

    assert api.requests == [
        (
            f"https://graph.facebook.com/v26.0/{PHONE_NUMBER_ID}/messages",
            {"Authorization": "Bearer test-access-token"},
            {
                "messaging_product": "whatsapp",
                "recipient_type": "individual",
                "to": SUPERVISOR,
                "type": "text",
                "text": {"body": "Reply 1 to approve."},
            },
        )
    ]
    assert to_supervisor.delivered and to_supervisor.channel == "whatsapp"
    assert "wamid.TEST1" in to_supervisor.detail
    assert not to_owner.delivered and "no test phone" in to_owner.detail
    assert not to_stranger.delivered


def test_a_message_meta_refuses_is_reported_not_raised() -> None:
    # Meta refuses a free-form message once the phone's 24-hour window has closed.
    refusal = urllib.error.HTTPError(
        "https://graph.facebook.com",
        400,
        "Bad Request",
        Message(),
        io.BytesIO(b'{"error": {"message": "Re-engagement message", "code": 131047}}'),
    )
    channel = WhatsAppChannel(whatsapp_settings(), post=FakeGraphApi(refusal).post)

    result = channel.send(record(1, "supervisor"))

    assert not result.delivered
    assert "Re-engagement message" in result.detail


def test_the_whatsapp_channel_needs_its_settings() -> None:
    settings = Settings(alert_channel="whatsapp", whatsapp_phone_number_id=PHONE_NUMBER_ID)

    with pytest.raises(ValueError, match="WHATSAPP_ACCESS_TOKEN.*WHATSAPP_APP_SECRET"):
        alert_channel(settings)


def test_kapso_sends_the_same_message_through_its_api() -> None:
    api = FakeGraphApi()
    channel = KapsoChannel(kapso_settings(), post=api.post)

    result = channel.send(record(1, "supervisor"))

    [(url, headers, payload)] = api.requests
    assert url == f"https://api.kapso.ai/meta/whatsapp/v24.0/{PHONE_NUMBER_ID}/messages"
    assert headers == {"X-API-Key": "test-kapso-key"}
    assert payload["to"] == SUPERVISOR
    assert payload["text"] == {"body": "Reply 1 to approve."}
    assert result.delivered and result.channel == "kapso"
    assert isinstance(alert_channel(kapso_settings()), KapsoChannel)


def test_kapso_s_own_refusal_is_reported_in_its_words() -> None:
    # Kapso checks the 24-hour window itself and answers with a plain error string.
    refusal = urllib.error.HTTPError(
        "https://api.kapso.ai",
        422,
        "Unprocessable Entity",
        Message(),
        io.BytesIO(b'{"error": "Cannot send non-template messages outside the 24-hour window."}'),
    )
    channel = KapsoChannel(kapso_settings(), post=FakeGraphApi(refusal).post)

    result = channel.send(record(1, "supervisor"))

    assert not result.delivered
    assert "outside the 24-hour window" in result.detail


def test_the_kapso_channel_needs_its_settings() -> None:
    settings = Settings(alert_channel="kapso", kapso_phone_number_id=PHONE_NUMBER_ID)

    with pytest.raises(ValueError, match="KAPSO_API_KEY.*KAPSO_WEBHOOK_SECRET"):
        alert_channel(settings)


def test_recipients_name_known_roles_and_full_numbers() -> None:
    assert parse_recipients(f" supervisor={SUPERVISOR} ,operator={OPERATOR}") == {
        "supervisor": SUPERVISOR,
        "operator": OPERATOR,
    }
    assert parse_recipients("") == {}
    with pytest.raises(ValueError, match="manager"):
        parse_recipients(f"manager={SUPERVISOR}")
    with pytest.raises(ValueError, match="\\+"):
        parse_recipients("supervisor=9800000001")
