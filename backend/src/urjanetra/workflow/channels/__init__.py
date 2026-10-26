"""Where alerts are delivered besides the in-app preview."""

from urjanetra.settings import Settings
from urjanetra.workflow.alerts import AlertChannel, MockChannel
from urjanetra.workflow.channels.whatsapp import WhatsAppChannel


def alert_channel(settings: Settings) -> AlertChannel:
    """The channel URJANETRA_ALERT_CHANNEL names; the mock channel unless it says "whatsapp"."""
    if settings.alert_channel == "whatsapp":
        return WhatsAppChannel(settings)
    return MockChannel()
