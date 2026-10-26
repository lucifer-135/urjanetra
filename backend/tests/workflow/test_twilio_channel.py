from types import SimpleNamespace

import pytest
from twilio.base.exceptions import TwilioException

from urjanetra.settings import Settings
from urjanetra.workflow.alerts import AlertRecord, MockChannel
from urjanetra.workflow.channels import alert_channel
from urjanetra.workflow.channels.twilio import TwilioChannel, parse_recipients

SANDBOX = "whatsapp:+14155238886"
SUPERVISOR = "+919800000001"
OPERATOR = "+919800000002"


class FakeMessages:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.sent: list[dict[str, str]] = []

    def create(self, *, from_: str, to: str, body: str) -> SimpleNamespace:
        if self.error is not None:
            raise self.error
        self.sent.append({"from": from_, "to": to, "body": body})
        return SimpleNamespace(sid=f"SM{len(self.sent)}")


class FakeTwilio:
    def __init__(self, error: Exception | None = None) -> None:
        self.messages = FakeMessages(error)


def twilio_settings() -> Settings:
    return Settings(
        alert_channel="twilio",
        twilio_account_sid="AC_TEST",
        twilio_auth_token="test-auth-token",
        twilio_whatsapp_from=SANDBOX,
        alert_test_recipients=f"supervisor={SUPERVISOR}, operator={OPERATOR}",
    )


def record(alert_id: int, role: str) -> AlertRecord:
    return AlertRecord(alert_id, "recommendation_for_approval", role, "en", "Reply 1 to approve.")


def test_alerts_use_the_mock_channel_when_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("URJANETRA_ALERT_CHANNEL", raising=False)

    assert isinstance(alert_channel(Settings()), MockChannel)


def test_outbound_messages_go_only_to_test_recipients() -> None:
    fake = FakeTwilio()
    channel = TwilioChannel(twilio_settings(), client=fake)

    to_supervisor = channel.send(record(1, "supervisor"))
    to_owner = channel.send(record(2, "owner"))

    assert fake.messages.sent == [
        {"from": SANDBOX, "to": f"whatsapp:{SUPERVISOR}", "body": "Reply 1 to approve."}
    ]
    assert to_supervisor.delivered and to_supervisor.channel == "twilio"
    assert not to_owner.delivered
    assert "no test phone" in to_owner.detail


def test_a_failed_send_is_reported_not_raised() -> None:
    channel = TwilioChannel(twilio_settings(), client=FakeTwilio(TwilioException("unreachable")))

    result = channel.send(record(1, "supervisor"))

    assert not result.delivered
    assert "unreachable" in result.detail


def test_the_twilio_channel_needs_its_settings() -> None:
    with pytest.raises(ValueError, match="TWILIO_AUTH_TOKEN"):
        TwilioChannel(Settings(alert_channel="twilio", twilio_account_sid="AC_TEST"))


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
