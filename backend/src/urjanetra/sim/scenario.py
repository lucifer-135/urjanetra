"""Scenario: the scripted events, decisions and chapters of a simulated story."""

import datetime as dt
from dataclasses import dataclass
from importlib import resources
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict

from urjanetra.domain.time import day_index, day_start_ts, minutes_since_midnight

EventKind = Literal[
    "air_leak", "bearing_wear", "pump_wear", "sand_left_running", "extra_fettling_shift"
]


class _ScenarioModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ScenarioEvent(_ScenarioModel):
    code: str
    kind: EventKind
    day: int
    time: dt.time = dt.time(0, 0)
    last_day: int | None = None
    target: str | None = None
    params: dict[str, float] = {}
    ends_with: str | None = None

    @property
    def start_ts(self) -> int:
        return day_start_ts(self.day) + minutes_since_midnight(self.time) * 60


class ScriptedDecision(_ScenarioModel):
    day: int
    time: dt.time
    step: Literal["approve", "reject", "later", "done"]
    action: str | None = None
    target: str | None = None
    params: dict[str, float] = {}
    reason: str | None = None
    # The scenario itself proposes the action, as in the E5 guardrail test.
    propose: bool = False


class DailyPlanApproval(_ScenarioModel):
    from_day: int
    time: dt.time


class Chapter(_ScenarioModel):
    day: int
    title: str


@dataclass(frozen=True)
class ActiveEvent:
    code: str
    kind: EventKind
    start_ts: int
    target: str | None
    params: dict[str, float]
    ends_with: str | None


class Scenario(_ScenarioModel):
    name: str
    days: int
    landing_day: int
    landing_time: dt.time
    events: tuple[ScenarioEvent, ...]
    scripted_decisions: tuple[ScriptedDecision, ...]
    daily_plan_approval: DailyPlanApproval
    chapters: tuple[Chapter, ...]

    def active_events(self, ts: int) -> list[ActiveEvent]:
        """Events that have started by `ts` and whose last day has not passed.

        Whether an action has already ended an event is decided by `behaviour_for`.
        """
        today = day_index(ts)
        return [
            ActiveEvent(
                code=event.code,
                kind=event.kind,
                start_ts=event.start_ts,
                target=event.target,
                params=dict(event.params),
                ends_with=event.ends_with,
            )
            for event in self.events
            if event.start_ts <= ts and (event.last_day is None or today <= event.last_day)
        ]


def load_scenario(name: str) -> Scenario:
    packaged = resources.files("urjanetra").joinpath("config", f"scenario_{name}.yaml")
    return Scenario.model_validate(yaml.safe_load(packaged.read_text(encoding="utf-8")))
