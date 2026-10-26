"""Settings read from URJANETRA_* environment variables (ARCHITECTURE.md section 12)."""

from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Fields can also be set by name in code (tests do), not only through their variables.
    model_config = SettingsConfigDict(env_prefix="URJANETRA_", populate_by_name=True)

    # Folder holding story.sqlite, counterfactual.sqlite and runtime.sqlite.
    data_dir: Path = Path("data")
    # Built frontend to serve at "/"; defaults to frontend/dist in the repository.
    frontend_dist: Path | None = None
    # The address visitors use, such as https://urjanetra.onrender.com. Twilio signs its webhook
    # calls with this address, which a proxy in front of the server hides from the request.
    public_url: str | None = None
    # The MQTT broker that edge gateways publish to (mqtt://host:port). When it is set, the
    # backend ingests their batches. The variable is MQTT_URL, without the URJANETRA_ prefix.
    mqtt_url: str | None = Field(default=None, validation_alias="MQTT_URL")

    # "twilio" also sends alerts to the team's test phones through the WhatsApp sandbox (F16);
    # the in-app preview works either way. The Twilio variables have no URJANETRA_ prefix.
    alert_channel: Literal["mock", "twilio"] = "mock"
    twilio_account_sid: str | None = Field(default=None, validation_alias="TWILIO_ACCOUNT_SID")
    twilio_auth_token: SecretStr | None = Field(default=None, validation_alias="TWILIO_AUTH_TOKEN")
    # The sandbox's sender, such as whatsapp:+14155238886.
    twilio_whatsapp_from: str | None = Field(default=None, validation_alias="TWILIO_WHATSAPP_FROM")
    # Who gets real messages, by role: "supervisor=+919800000001,operator=+919800000002".
    alert_test_recipients: str = Field(default="", validation_alias="ALERT_TEST_RECIPIENTS")
