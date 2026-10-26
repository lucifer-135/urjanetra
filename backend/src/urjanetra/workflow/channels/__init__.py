"""Where alerts are delivered besides the in-app preview."""

from urjanetra.settings import Settings
from urjanetra.workflow.alerts import AlertChannel, MockChannel
from urjanetra.workflow.channels.twilio import TwilioChannel


def alert_channel(settings: Settings) -> AlertChannel:
    """The channel URJANETRA_ALERT_CHANNEL names; the mock channel unless it says "twilio"."""
    if settings.alert_channel == "twilio":
        return TwilioChannel(settings)
    return MockChannel()
