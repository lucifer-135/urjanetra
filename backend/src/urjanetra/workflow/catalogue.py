"""The action catalogue: what each action is, who approves it and which checks it needs."""

from dataclasses import dataclass, field
from enum import StrEnum
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, ValidationError

ApprovalLevel = Literal["inform", "approve", "auto"]
CHECK_NAMES = (
    "chemistry_and_tap_temperature",
    "due_dates_and_shift_plan",
    "demand_limit_and_capacity",
    "safety_interlocks",
)


class Touch(StrEnum):
    NON_CRITICAL_LOAD = "non_critical_load"
    FURNACE_PRACTICE = "furnace_practice"
    FURNACE_POWER = "furnace_power"
    POURING = "pouring"
    PROCESS_SETTINGS = "process_settings"
    SCHEDULE = "schedule"
    MAINTENANCE = "maintenance"
    UTILITY_INTERLOCK = "utility_interlock"


# These can hurt metal, people or equipment, so a person must approve every change to them.
NEVER_AUTOMATIC = frozenset({Touch.FURNACE_POWER, Touch.POURING, Touch.PROCESS_SETTINGS})


class CatalogueError(ValueError):
    """The action catalogue is invalid; the message names the action."""


@dataclass(frozen=True)
class ActionSpec:
    code: str
    title: str
    level: ApprovalLevel
    touches: frozenset[Touch]
    checks: tuple[str, ...]
    default_params: dict[str, float] = field(default_factory=dict)
    # Approval puts the action in effect at once (a melting plan for its day).
    effective_on_approval: bool = False


class _ActionEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    level: ApprovalLevel
    touches: list[Touch]
    checks: list[str] = []
    default_params: dict[str, float] = {}
    effective_on_approval: bool = False


class _CatalogueFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actions: dict[str, _ActionEntry]


@cache
def default_catalogue() -> dict[str, ActionSpec]:
    """The packaged catalogue, loaded once."""
    return load_catalogue()


def load_catalogue(path: Path | None = None) -> dict[str, ActionSpec]:
    """Load and check the catalogue; the packaged config/actions.yaml by default."""
    if path is None:
        text = resources.files("urjanetra.config").joinpath("actions.yaml").read_text("utf-8")
    else:
        text = path.read_text(encoding="utf-8")
    try:
        document = _CatalogueFile.model_validate(yaml.safe_load(text))
    except ValidationError as error:
        raise CatalogueError(f"the action catalogue is invalid: {error}") from error

    catalogue = {}
    for code, entry in document.actions.items():
        touches = frozenset(entry.touches)
        if entry.level == "auto" and touches & NEVER_AUTOMATIC:
            names = ", ".join(sorted(touch.value for touch in touches & NEVER_AUTOMATIC))
            raise CatalogueError(f"{code} is automatic but touches {names}; it needs approval")
        unknown = [check for check in entry.checks if check not in CHECK_NAMES]
        if unknown:
            raise CatalogueError(f"{code} names unknown checks: {', '.join(unknown)}")
        catalogue[code] = ActionSpec(
            code=code,
            title=entry.title,
            level=entry.level,
            touches=touches,
            checks=tuple(entry.checks),
            default_params=dict(entry.default_params),
            effective_on_approval=entry.effective_on_approval,
        )
    return catalogue
