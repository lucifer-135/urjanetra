from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sqlalchemy import select

from urjanetra.analytics.anomaly import anomaly_events, features_15min, train_anomaly
from urjanetra.domain.config import load_tariff_config
from urjanetra.domain.time import LEARNING_DAYS, day_start_ts, is_working_day
from urjanetra.store.db import make_engine
from urjanetra.store.tables import channel, waste_event

SLOT = 900
HOUR = 3600
SEED = 42


def air_slots(first_day: int, days: int, kw: float = 23.0) -> pd.DataFrame:
    """Synthetic compressor slots: steady on working days, off on Sundays."""
    rng = np.random.default_rng(7)
    rows = []
    for day in range(first_day, first_day + days):
        working = is_working_day(day)
        for slot in range(96):
            level = kw * (1 + rng.normal(0, 0.002)) if working else 0.0
            rows.append(
                {
                    "channel": "AIR",
                    "slot_ts": day_start_ts(day) + slot * SLOT,
                    "mean_kw": level,
                    "max_kw": level * 1.002,
                    "std_kw": 0.02 * (level > 0),
                    "working": float(working),
                    "slot_of_day": slot,
                }
            )
    return pd.DataFrame(rows)


def with_level(frame: pd.DataFrame, first_ts: int, slots: int, kw: float) -> pd.DataFrame:
    changed = frame.copy()
    affected = (changed["slot_ts"] >= first_ts) & (changed["slot_ts"] < first_ts + slots * SLOT)
    changed.loc[affected, ["mean_kw", "max_kw"]] = kw
    return changed


def test_training_deterministic() -> None:
    training = air_slots(1, 14)

    first, second = train_anomaly(training, SEED), train_anomaly(training, SEED)

    assert first.thresholds() == second.thresholds()


def test_step_up_is_an_event() -> None:
    models = train_anomaly(air_slots(1, 14), SEED)
    step_start = day_start_ts(15) + 14 * HOUR + 15 * 60
    later = with_level(air_slots(15, 1), step_start, 3, 31.0)

    drafts = anomaly_events(models, later, load_tariff_config())

    assert [(d.rule_code, d.channel) for d in drafts] == [("ANOMALY", "AIR")]
    assert drafts[0].start_ts == step_start
    # Two unusual slots in a row are needed, so the event is detected after the second one.
    assert drafts[0].detected_ts == step_start + 2 * SLOT
    assert drafts[0].end_ts == step_start + 3 * SLOT
    assert drafts[0].evidence["extra_kw"] == pytest.approx(8.0, abs=0.1)


def test_lower_load_is_not_an_event() -> None:
    models = train_anomaly(air_slots(1, 14), SEED)
    # Approved savings lower the load; only extra load is unusual.
    later = with_level(air_slots(15, 1), day_start_ts(15) + 10 * HOUR, 8, 19.0)

    assert anomaly_events(models, later, load_tariff_config()) == []


def test_a_slot_scored_once_is_not_scored_again(monkeypatch: pytest.MonkeyPatch) -> None:
    # Live mode looks back over the same slots after every 15-minute window.
    models = train_anomaly(air_slots(1, 14), SEED)
    later = with_level(air_slots(15, 1), day_start_ts(15) + 14 * HOUR, 3, 31.0)
    first = anomaly_events(models, later, load_tariff_config())
    forest = models.channels["AIR"].forest
    scored: list[int] = []
    score_samples = forest.score_samples
    monkeypatch.setattr(
        forest, "score_samples", lambda rows: scored.append(len(rows)) or score_samples(rows)
    )

    again = anomaly_events(models, later, load_tariff_config())

    assert again == first
    assert scored == []


@pytest.mark.slow
def test_e1_detected(demo_story: Path) -> None:
    leak_day = day_start_ts(38)
    engine = make_engine(demo_story)
    with engine.connect() as connection:
        air_id = connection.execute(
            select(channel.c.id).where(channel.c.code == "AIR")
        ).scalar_one()
        events = connection.execute(
            select(waste_event.c.start_ts, waste_event.c.detected_ts).where(
                waste_event.c.rule_code == "ANOMALY",
                waste_event.c.channel_id == air_id,
                waste_event.c.start_ts >= leak_day,
                waste_event.c.start_ts < leak_day + 24 * HOUR,
            )
        ).all()
    engine.dispose()

    assert len(events) == 1
    start_ts, detected_ts = events[0]
    assert leak_day + 14 * HOUR + 15 * 60 <= start_ts <= leak_day + 15 * HOUR
    # Within one shift of the 14:20 rupture.
    assert detected_ts <= leak_day + 22 * HOUR + 20 * 60


@pytest.mark.slow
def test_false_alert_rate(counterfactual_story: Path) -> None:
    engine = make_engine(counterfactual_story)
    with engine.connect() as connection:
        training = features_15min(connection, day_start_ts(1), day_start_ts(LEARNING_DAYS + 1))
        weeks_5_to_16 = features_15min(
            connection, day_start_ts(LEARNING_DAYS + 1), day_start_ts(113)
        )
    engine.dispose()

    drafts = anomaly_events(train_anomaly(training, SEED), weeks_5_to_16, load_tariff_config())

    # The counterfactual plant never changes, so every event would be a false alert.
    assert len(drafts) <= 12
