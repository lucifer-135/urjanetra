"""Meta's WhatsApp Cloud API channel (PRD.md F16, DECISIONS.md D28).

Alerts go only to the team's test phones in ALERT_TEST_RECIPIENTS, one number for each role; an
alert for a role without a number stays in the in-app preview only. WhatsApp takes a free-form
text only within 24 hours of the phone's last message, so each test phone sends a message first.
Meta refuses anything outside that window, and a refused or failed send is reported in the
result rather than raised, so it never stops the plant's pipeline. Requests use the standard
library, so the channel needs no HTTP client package.

Kapso (D30) offers the same Cloud API at its own address with its own numbers, so the Kapso
channel sends exactly the same requests there, authorised with a Kapso API key.
"""

import json
import logging
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping

from urjanetra.settings import Settings
from urjanetra.workflow.alerts import RECIPIENT_LANGUAGE, AlertRecord, DeliveryResult

logger = logging.getLogger(__name__)

GRAPH_API = "https://graph.facebook.com/v26.0"
KAPSO_API = "https://api.kapso.ai/meta/whatsapp/v24.0"
TIMEOUT_S = 10

# Sends a JSON request and returns the JSON answer; raises urllib's errors when it fails.
Post = Callable[[str, Mapping[str, str], Mapping[str, object]], Mapping[str, object]]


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


def post_json(
    url: str, headers: Mapping[str, str], payload: Mapping[str, object]
) -> Mapping[str, object]:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={**headers, "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
        answer: object = json.load(response)
    if not isinstance(answer, dict):
        raise TypeError(f"the Graph API answered with {answer!r}, not a JSON object")
    return answer


class WhatsAppChannel:
    name = "whatsapp"

    def __init__(self, settings: Settings, post: Post = post_json) -> None:
        # The webhook needs the app secret and verify token; checking them here stops a server
        # that could send but not receive replies from starting at all.
        required = {
            "WHATSAPP_ACCESS_TOKEN": settings.whatsapp_access_token,
            "WHATSAPP_PHONE_NUMBER_ID": settings.whatsapp_phone_number_id,
            "WHATSAPP_APP_SECRET": settings.whatsapp_app_secret,
            "WHATSAPP_VERIFY_TOKEN": settings.whatsapp_verify_token,
        }
        missing = [variable for variable, value in required.items() if not value]
        token, phone_number_id = settings.whatsapp_access_token, settings.whatsapp_phone_number_id
        if missing or token is None or not phone_number_id:
            raise ValueError(f"URJANETRA_ALERT_CHANNEL=whatsapp also needs {', '.join(missing)}")
        self._url = f"{GRAPH_API}/{phone_number_id}/messages"
        self._headers = {"Authorization": f"Bearer {token.get_secret_value()}"}
        self._recipients = parse_recipients(settings.alert_test_recipients)
        self._post = post

    def send(self, alert: AlertRecord) -> DeliveryResult:
        number = self._recipients.get(alert.recipient_role)
        if number is None:
            return DeliveryResult(
                False,
                self.name,
                f"There is no test phone for the {alert.recipient_role}; "
                "the message is in the in-app preview only.",
            )
        return self.send_text(number, alert.body)

    def send_text(self, number: str, body: str) -> DeliveryResult:
        """A text message to one of the test phones; any other number gets nothing."""
        if number not in self._recipients.values():
            return DeliveryResult(False, self.name, f"{number} is not one of the test phones.")
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": number,
            "type": "text",
            "text": {"body": body},
        }
        try:
            answer = self._post(self._url, self._headers, payload)
        except urllib.error.HTTPError as error:
            reason = _api_error(error)
            logger.warning("WhatsApp refused a message to %s: %s", number, reason)
            return DeliveryResult(False, self.name, f"WhatsApp refused the message: {reason}")
        except (OSError, ValueError, TypeError) as error:
            logger.warning("WhatsApp message to %s failed: %s", number, error)
            return DeliveryResult(False, self.name, f"The message was not sent: {error}")
        return DeliveryResult(True, self.name, f"Sent to {number} ({_message_id(answer)}).")


class KapsoChannel(WhatsAppChannel):
    name = "kapso"

    def __init__(self, settings: Settings, post: Post = post_json) -> None:
        # As for Meta, the webhook secret is checked here so a server that could send but not
        # receive replies does not start.
        required = {
            "KAPSO_API_KEY": settings.kapso_api_key,
            "KAPSO_PHONE_NUMBER_ID": settings.kapso_phone_number_id,
            "KAPSO_WEBHOOK_SECRET": settings.kapso_webhook_secret,
        }
        missing = [variable for variable, value in required.items() if not value]
        api_key, phone_number_id = settings.kapso_api_key, settings.kapso_phone_number_id
        if missing or api_key is None or not phone_number_id:
            raise ValueError(f"URJANETRA_ALERT_CHANNEL=kapso also needs {', '.join(missing)}")
        self._url = f"{KAPSO_API}/{phone_number_id}/messages"
        self._headers = {"X-API-Key": api_key.get_secret_value()}
        self._recipients = parse_recipients(settings.alert_test_recipients)
        self._post = post


def _api_error(error: urllib.error.HTTPError) -> str:
    """The API's own explanation from an error answer, such as "Re-engagement message".

    Meta nests it as {"error": {"message": ...}}; Kapso's own checks answer {"error": "..."}.
    """
    try:
        reason = json.loads(error.read())["error"]
        return str(reason if isinstance(reason, str) else reason["message"])
    except (ValueError, KeyError, TypeError):
        return f"HTTP {error.code} {error.reason}"


def _message_id(answer: Mapping[str, object]) -> str:
    messages = answer.get("messages")
    if isinstance(messages, list) and messages and isinstance(messages[0], dict):
        return str(messages[0].get("id", "no message id"))
    return "no message id"
