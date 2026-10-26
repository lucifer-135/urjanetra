"""Replies from the WhatsApp sandbox (PRD.md F16): Twilio posts each incoming message here.

A reply is used only when Twilio's signature is valid and it comes from one of the test phones in
ALERT_TEST_RECIPIENTS. It answers the newest message waiting for that phone's role, through the
same path as a reply in the in-app preview, and the outcome goes back to the phone.
"""

from typing import Annotated
from urllib.parse import parse_qsl

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from twilio.request_validator import RequestValidator
from twilio.twiml.messaging_response import MessagingResponse

from urjanetra.api.deps import Context
from urjanetra.api.errors import ERROR_RESPONSES, ApiError
from urjanetra.api.routers.alerts import apply_reply
from urjanetra.runtime.clock import SimClock
from urjanetra.runtime.pipeline import RuntimeContext
from urjanetra.settings import Settings
from urjanetra.workflow.alerts import latest_awaiting_alert, parse_reply_text
from urjanetra.workflow.channels.twilio import WHATSAPP_PREFIX, parse_recipients

router = APIRouter(prefix="/api/webhooks", tags=["webhooks"], responses=ERROR_RESPONSES)

NOT_A_TEST_PHONE = "This number is not one of the demo's test phones, so the reply was not used."
HOW_TO_REPLY = "Please reply with 1, 2 or 3. To reject, send 2 and your reason, such as: 2 No crew."
NOTHING_WAITING = "There is no message waiting for your reply."


async def form_fields(request: Request) -> dict[str, str]:
    """The form Twilio posts, read without adding a form-parsing dependency."""
    body = (await request.body()).decode("utf-8")
    return dict(parse_qsl(body, keep_blank_values=True))


FormFields = Annotated[dict[str, str], Depends(form_fields)]


@router.post(
    "/twilio",
    response_class=Response,
    responses={200: {"content": {"application/xml": {}}, "description": "TwiML reply"}},
)
def twilio_reply(request: Request, fields: FormFields, ctx: Context) -> Response:
    """An incoming WhatsApp message, answered with TwiML that Twilio sends back to the phone."""
    settings: Settings = request.app.state.settings
    if settings.alert_channel != "twilio" or settings.twilio_auth_token is None:
        raise ApiError(404, "WhatsApp replies are not switched on for this demo.")
    # Twilio signs the address it called, which a proxy in front of the server hides.
    url = str(request.url)
    if settings.public_url:
        query = f"?{request.url.query}" if request.url.query else ""
        url = settings.public_url.rstrip("/") + request.url.path + query
    validator = RequestValidator(settings.twilio_auth_token.get_secret_value())
    if not validator.validate(url, fields, request.headers.get("X-Twilio-Signature", "")):
        raise ApiError(403, "The request is not signed by Twilio.")

    answer = MessagingResponse()
    answer.message(_reply_outcome(ctx, settings, fields.get("From", ""), fields.get("Body", "")))
    return Response(str(answer), media_type="application/xml")


def _reply_outcome(ctx: RuntimeContext, settings: Settings, sender: str, body: str) -> str:
    number = sender.removeprefix(WHATSAPP_PREFIX)
    recipients = parse_recipients(settings.alert_test_recipients)
    roles = [role for role, phone in recipients.items() if phone == number]
    if not roles:
        return NOT_A_TEST_PHONE
    reply = parse_reply_text(body)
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
