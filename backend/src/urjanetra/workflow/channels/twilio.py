"""The Twilio WhatsApp sandbox channel (PRD.md F16, DECISIONS.md D16).

Alerts go only to the team's test phones in ALERT_TEST_RECIPIENTS, one number for each role; an
alert for a role without a number stays in the in-app preview only. A message Twilio cannot send
is reported in the result rather than raised, so a failed send never stops the plant's pipeline.
"""

import logging
from typing import Protocol

from twilio.base.exceptions import TwilioException
from twilio.rest import Client

from urjanetra.settings import Settings
from urjanetra.workflow.alerts import RECIPIENT_LANGUAGE, AlertRecord, DeliveryResult

logger = logging.getLogger(__name__)

WHATSAPP_PREFIX = "whatsapp:"


class _Message(Protocol):
    sid: str


class _Messages(Protocol):
    def create(self, *, from_: str, to: str, body: str) -> _Message: ...


class TwilioClient(Protocol):
    @property
    def messages(self) -> _Messages: ...


def parse_recipients(text: str) -> dict[str, str]:
    """Phone number by role, from comma-separated "role=+number" pairs."""
    recipients: dict[str, str] = {}
    for pair in text.split(","):
        if not pair.strip():
            continue
        role, separator, number = (part.strip() for part in pair.partition("="))
        if not separator or role not in RECIPIENT_LANGUAGE:
            raise ValueError(
                f"ALERT_TEST_RECIPIENTS: {pair.strip()!r} must be role=+number, with a role from "
                f"{', '.join(RECIPIENT_LANGUAGE)}"
            )
        if not (number.startswith("+") and number[1:].isdigit()):
            raise ValueError(
                f"ALERT_TEST_RECIPIENTS: the number for {role} must be in international form, "
                "such as +919800000001"
            )
        recipients[role] = number
    return recipients


class TwilioChannel:
    name = "twilio"

    def __init__(self, settings: Settings, client: TwilioClient | None = None) -> None:
        sid, token, sender = (
            settings.twilio_account_sid,
            settings.twilio_auth_token,
            settings.twilio_whatsapp_from,
        )
        if not sid or token is None or not sender:
            missing = [
                variable
                for variable, value in (
                    ("TWILIO_ACCOUNT_SID", sid),
                    ("TWILIO_AUTH_TOKEN", token),
                    ("TWILIO_WHATSAPP_FROM", sender),
                )
                if not value
            ]
            raise ValueError(f"URJANETRA_ALERT_CHANNEL=twilio also needs {', '.join(missing)}")
        self._sender = sender
        self._recipients = parse_recipients(settings.alert_test_recipients)
        self._client: TwilioClient = client or Client(sid, token.get_secret_value())

    def send(self, alert: AlertRecord) -> DeliveryResult:
        number = self._recipients.get(alert.recipient_role)
        if number is None:
            return DeliveryResult(
                False,
                self.name,
                f"There is no test phone for the {alert.recipient_role}; "
                "the message is in the in-app preview only.",
            )
        try:
            message = self._client.messages.create(
                from_=self._sender, to=WHATSAPP_PREFIX + number, body=alert.body
            )
        except TwilioException as error:
            logger.warning("Twilio did not send alert %d: %s", alert.id, error)
            return DeliveryResult(False, self.name, f"Twilio did not send the message: {error}")
        return DeliveryResult(
            True, self.name, f"Sent to the {alert.recipient_role}'s test phone ({message.sid})."
        )
