"""Settings read from URJANETRA_* environment variables (ARCHITECTURE.md section 12)."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="URJANETRA_")

    # Folder holding story.sqlite, counterfactual.sqlite and runtime.sqlite.
    data_dir: Path = Path("data")
    # Built frontend to serve at "/"; defaults to frontend/dist in the repository.
    frontend_dist: Path | None = None
