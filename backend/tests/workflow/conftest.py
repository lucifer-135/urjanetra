from collections.abc import Callable

import pytest
from sqlalchemy import Connection

from urjanetra.domain.config import load_plant_config
from urjanetra.domain.time import day_start_ts
from urjanetra.workflow.catalogue import load_catalogue
from urjanetra.workflow.constraints import ConstraintContext
from urjanetra.workflow.recommend import Finding, recommend

# Day 40 is in the improvement phase, so findings get their catalogue approval level.
DAY_40 = day_start_ts(40)


def _hold_finding(kwh_per_day: float = 400.0, source_id: int = 1) -> Finding:
    return Finding(
        action_code="A3",
        target=None,
        source_type="waste_event",
        source_id=source_id,
        params={"hold_target_min": 15.0},
        expected_kwh_per_day=kwh_per_day,
        expected_inr_per_day=kwh_per_day * 7.5,
        evidence={"mean_hold_min": 30.0},
    )


@pytest.fixture
def hold_finding() -> Callable[..., Finding]:
    """A W-HOLD finding (action A3) from waste event `source_id`."""
    return _hold_finding


@pytest.fixture
def propose(conn: Connection) -> Callable[..., int]:
    """Create a recommendation from a finding (a W-HOLD one by default) and return its id."""

    def make(finding: Finding | None = None, ts: int = DAY_40) -> int:
        context = ConstraintContext(
            plant=load_plant_config(), now_ts=ts, furnace_last_on_ts={}, plan_kw_by_slot=None
        )
        [rec_id] = recommend(conn, [finding or _hold_finding()], load_catalogue(), context, ts)
        return rec_id

    return make
