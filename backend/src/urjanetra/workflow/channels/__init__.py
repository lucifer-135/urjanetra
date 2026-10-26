"""Where alerts are delivered besides the in-app preview."""

from urjanetra.settings import Settings
from urjanetra.workflow.alerts import AlertChannel, MockChannel
from urjanetra.workflow.channels.whatsapp import KapsoChannel, WhatsAppChannel


def alert_channel(settings: Settings) -> AlertChannel:
    """The channel URJANETRA_ALERT_CHANNEL names: "whatsapp", "kapso" or the mock channel."""
    if settings.alert_channel == "whatsapp":
        return WhatsAppChannel(settings)
    if settings.alert_channel == "kapso":
        return KapsoChannel(settings)
    return MockChannel()
