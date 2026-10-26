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
    # The MQTT broker that edge gateways publish to (mqtt://host:port). When it is set, the
    # backend ingests their batches. The variable is MQTT_URL, without the URJANETRA_ prefix.
    mqtt_url: str | None = Field(default=None, validation_alias="MQTT_URL")

    # "whatsapp" also sends alerts to the team's test phones through Meta's WhatsApp Cloud API
    # (F16); the in-app preview works either way. The WhatsApp variables have no URJANETRA_ prefix.
    alert_channel: Literal["mock", "whatsapp"] = "mock"
    whatsapp_access_token: SecretStr | None = Field(
        default=None, validation_alias="WHATSAPP_ACCESS_TOKEN"
    )
    # The sending number's id from the app's WhatsApp API Setup page, not the number itself.
    whatsapp_phone_number_id: str | None = Field(
        default=None, validation_alias="WHATSAPP_PHONE_NUMBER_ID"
    )
    # Meta signs each webhook call with the app secret.
    whatsapp_app_secret: SecretStr | None = Field(
        default=None, validation_alias="WHATSAPP_APP_SECRET"
    )
    # Chosen by the team and entered in the app's webhook settings; Meta sends it back once.
    whatsapp_verify_token: SecretStr | None = Field(
        default=None, validation_alias="WHATSAPP_VERIFY_TOKEN"
    )
    # Who gets real messages, by role: "supervisor=+919800000001,operator=+919800000002".
    alert_test_recipients: str = Field(default="", validation_alias="ALERT_TEST_RECIPIENTS")
