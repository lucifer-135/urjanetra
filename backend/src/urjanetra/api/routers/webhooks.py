"""Replies from WhatsApp (PRD.md F16): Meta's Cloud API posts each incoming message here.

GET answers Meta's subscription check with the verify token. A POST is used only when its
X-Hub-Signature-256 matches the app secret, and only text messages from the test phones in
ALERT_TEST_RECIPIENTS count. Each answers the newest message waiting for that phone's role,
through the same path as a reply in the in-app preview, and the outcome is sent back to the phone.
Meta retries any delivery it thinks failed, so a message id that was already handled is skipped.

With the Kapso channel (D30), Kapso posts its own whatsapp.message.received events (payload v2)
to /kapso and signs them with the webhook's secret key in X-Webhook-Signature; there is no
subscription check. Kapso sends that event only after it has stored the message. Its raw Meta
forwarding arrives earlier, and an immediate answer was then refused as outside the 24-hour
window, because Kapso had not yet seen the phone's message. Each address answers only when its
own channel is switched on.
"""

import hashlib
import hmac
import json
import logging
import threading
from collections import deque
from collections.abc import Iterable, Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import PlainTextResponse
from pydantic import SecretStr

from urjanetra.api.deps import Context
from urjanetra.api.errors import ERROR_RESPONSES, ApiError
from urjanetra.api.routers.alerts import apply_reply
from urjanetra.api.schemas import WebhookReceipt
from urjanetra.runtime.clock import SimClock
from urjanetra.runtime.pipeline import RuntimeContext
from urjanetra.settings import Settings
from urjanetra.workflow.alerts import latest_awaiting_alert, parse_reply_text
from urjanetra.workflow.channels.whatsapp import parse_recipients

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/webhooks", tags=["webhooks"], responses=ERROR_RESPONSES)

HOW_TO_REPLY = "Please reply with 1, 2 or 3. To reject, send 2 and your reason, such as: 2 No crew."
KAPSO_MESSAGE_RECEIVED = "whatsapp.message.received"
NOTHING_WAITING = "There is no message waiting for your reply."


class SeenMessages:
    """The latest message ids handled, so a delivery Meta repeats is used only once."""

    def __init__(self, size: int = 1000) -> None:
        self._order: deque[str] = deque(maxlen=size)
        self._ids: set[str] = set()
        # Webhook calls are served on several threads at once.
        self._lock = threading.Lock()

    def first_time(self, message_id: str) -> bool:
        with self._lock:
            if message_id in self._ids:
                return False
            if len(self._order) == self._order.maxlen:
                self._ids.discard(self._order[0])
            self._order.append(message_id)
            self._ids.add(message_id)
            return True


async def raw_body(request: Request) -> bytes:
    """The body exactly as Meta sent it, which is what the signature covers."""
    return await request.body()


RawBody = Annotated[bytes, Depends(raw_body)]


@router.get("/whatsapp", response_class=PlainTextResponse)
def verify_subscription(
    request: Request,
    mode: Annotated[str, Query(alias="hub.mode")] = "",
    token: Annotated[str, Query(alias="hub.verify_token")] = "",
    challenge: Annotated[str, Query(alias="hub.challenge")] = "",
) -> str:
    """Meta's check when the webhook is set up: echo the challenge if the token matches."""
    expected = _channel_settings(request, "whatsapp").whatsapp_verify_token
    if (
        mode != "subscribe"
        or expected is None
        or not hmac.compare_digest(token, expected.get_secret_value())
    ):
        raise ApiError(403, "The verify token does not match.")
    return challenge


@router.post("/whatsapp", response_model=WebhookReceipt)
def receive_messages(request: Request, body: RawBody, ctx: Context) -> WebhookReceipt:
    """Incoming WhatsApp messages; each reply's outcome is sent back to its phone."""
    settings = _channel_settings(request, "whatsapp")
    secret = settings.whatsapp_app_secret
    signature = request.headers.get("X-Hub-Signature-256", "")
    if secret is None or not _signed_with(secret.get_secret_value(), body, signature):
        raise ApiError(403, "The request is not signed by Meta.")
    return _answer_replies(request, ctx, settings, _text_messages(_json(body)))


@router.post("/kapso", response_model=WebhookReceipt)
def receive_kapso_messages(request: Request, body: RawBody, ctx: Context) -> WebhookReceipt:
    """Incoming WhatsApp messages from Kapso; each reply's outcome is sent back to its phone."""
    settings = _channel_settings(request, "kapso")
    secret = settings.kapso_webhook_secret
    signature = request.headers.get("X-Webhook-Signature", "").lower()
    if secret is None or not hmac.compare_digest(signature, _hmac_hex(secret, body)):
        raise ApiError(403, "The request is not signed by Kapso.")
    # Answering with an error would make Kapso retry an event that is simply not needed here.
    if request.headers.get("X-Webhook-Event") != KAPSO_MESSAGE_RECEIVED:
        return WebhookReceipt(replies=0)
    return _answer_replies(request, ctx, settings, _kapso_text_message(_json(body)))


def _json(body: bytes) -> object:
    try:
        payload: object = json.loads(body)
    except ValueError as error:
        raise ApiError(422, "The notification is not JSON.") from error
    return payload


def _answer_replies(
    request: Request,
    ctx: RuntimeContext,
    settings: Settings,
    messages: Iterable[tuple[str, str, str]],
) -> WebhookReceipt:
    channel = request.app.state.alert_channel
    seen: SeenMessages = request.app.state.whatsapp_messages
    roles_by_number: dict[str, list[str]] = {}
    for role, number in parse_recipients(settings.alert_test_recipients).items():
        roles_by_number.setdefault(number, []).append(role)
    replies = 0
    for message_id, number, text in messages:
        if not seen.first_time(message_id):
            continue
        roles = roles_by_number.get(number)
        if roles is None:
            logger.info("Ignored a WhatsApp message from %s, which is not a test phone", number)
            continue
        channel.send_text(number, _reply_outcome(ctx, roles, text))
        replies += 1
    return WebhookReceipt(replies=replies)


def _channel_settings(request: Request, channel: str) -> Settings:
    settings: Settings = request.app.state.settings
    if settings.alert_channel != channel:
        raise ApiError(404, "WhatsApp replies are not switched on for this demo.")
    return settings


def _signed_with(secret: str, body: bytes, signature: str) -> bool:
    expected = "sha256=" + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature, expected)


def _hmac_hex(secret: SecretStr, body: bytes) -> str:
    return hmac.new(secret.get_secret_value().encode("utf-8"), body, hashlib.sha256).hexdigest()


def _text_messages(payload: object) -> Iterator[tuple[str, str, str]]:
    """Message id, sender as +number, and text of each text message in a notification.

    Delivery and read receipts arrive at the same address and carry no messages. Anything that
    is not shaped like a text message is skipped: an error answer would make Meta retry it.
    """
    for entry in _dicts(payload.get("entry") if isinstance(payload, dict) else None):
        for change in _dicts(entry.get("changes")):
            value = change.get("value")
            for message in _dicts(value.get("messages") if isinstance(value, dict) else None):
                text = message.get("text")
                body = text.get("body") if isinstance(text, dict) else None
                message_id, sender = message.get("id"), message.get("from")
                if (
                    message.get("type") == "text"
                    and isinstance(message_id, str)
                    and isinstance(sender, str)
                    and isinstance(body, str)
                ):
                    yield message_id, "+" + sender, body


def _kapso_text_message(payload: object) -> Iterator[tuple[str, str, str]]:
    """Message id, sender as +number, and text of a Kapso whatsapp.message.received event.

    The sender is the conversation's number, which Kapso writes with or without the plus sign.
    """
    if not isinstance(payload, dict):
        return
    message, conversation = payload.get("message"), payload.get("conversation")
    if not isinstance(message, dict) or not isinstance(conversation, dict):
        return
    text = message.get("text")
    body = text.get("body") if isinstance(text, dict) else None
    message_id, sender = message.get("id"), conversation.get("phone_number")
    if (
        message.get("type") == "text"
        and isinstance(message_id, str)
        and isinstance(sender, str)
        and isinstance(body, str)
    ):
        yield message_id, "+" + sender.lstrip("+"), body


def _dicts(items: object) -> list[dict[str, object]]:
    return [item for item in items if isinstance(item, dict)] if isinstance(items, list) else []


def _reply_outcome(ctx: RuntimeContext, roles: list[str], text: str) -> str:
    reply = parse_reply_text(text)
    if reply is None:
        return HOW_TO_REPLY
    alert_id = latest_awaiting_alert(ctx.conn, roles, SimClock(ctx.conn).now())
    if alert_id is None:
        return NOTHING_WAITING
    code, reason = reply
    try:
        return apply_reply(ctx, alert_id, code, reason).message
    except ApiError as error:
        return error.message
