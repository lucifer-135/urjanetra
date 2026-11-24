import json
from pathlib import Path

import pytest
from sqlalchemy import select

from urjanetra.domain.time import day_index
from urjanetra.runtime.story import SeedReport
from urjanetra.store.db import make_engine
from urjanetra.store.tables import event_log, recommendation


def decisions(story: Path) -> list[tuple[int, str, str | None, str]]:
    """(day, action, target, status) for every scripted status change in the story."""
    engine = make_engine(story)
    with engine.connect() as connection:
        rows = connection.execute(
            select(
                event_log.c.ts_sim,
                recommendation.c.action_code,
                recommendation.c.target,
                event_log.c.payload_json,
            )
            .join(recommendation, recommendation.c.id == event_log.c.entity_id)
            .where(
                event_log.c.entity_type == "recommendation",
                event_log.c.event_type == "status_changed",
                event_log.c.actor_role.in_(("supervisor", "operator")),
            )
            .order_by(event_log.c.ts_sim)
        ).all()
    engine.dispose()
    return [
        (day_index(ts), action, target, json.loads(payload)["status"])
        for ts, action, target, payload in rows
    ]


@pytest.mark.slow
def test_story_decisions(full_seed: SeedReport) -> None:
    made = decisions(full_seed.story_path)

    # PRD.md section 5: approvals in weeks 5-6, a "Decide later" before A5, the planned-shift
    # rejection on day 56, the bearing and pump repairs, and the E5 guardrail test.
    expected = [
        (29, "A3", None, "approved"),
        (29, "A4", None, "approved"),
        (30, "A5", None, "deferred"),
        (30, "A1", None, "approved"),
        (30, "A2", None, "in_effect"),
        (31, "A5", None, "approved"),
        (35, "A1", None, "in_effect"),
        (36, "A9", None, "in_effect"),
        (39, "A1", None, "approved"),
        (42, "A1", None, "in_effect"),
        (49, "A7", "SAND", "in_effect"),
        (56, "A7", "FETT", "rejected"),
        (66, "A10", "M-SAND", "approved"),
        (70, "A10", "M-SAND", "in_effect"),
        (72, "A10", "M-PUMP", "approved"),
        (77, "A10", "M-PUMP", "in_effect"),
        (78, "A3", None, "approved"),
        (78, "A3", None, "in_effect"),
        (83, "A11", "A3", "approved"),
        (83, "A11", "A3", "in_effect"),
        (83, "A3", None, "reverted"),
        (88, "A12", "INC", "approved"),
        (89, "A12", "INC", "in_effect"),
    ]
    for step in expected:
        assert step in made, step
    assert full_seed.skipped_decisions == []
