import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, insert, select

from urjanetra.analytics.rules import (
    WasteEventDraft,
    evaluate_rules,
    learn_references,
    store_events,
)
from urjanetra.api.app import create_app
from urjanetra.domain.config import PlantConfig, TariffConfig, load_plant_config, load_tariff_config
from urjanetra.domain.time import day_start_ts
from urjanetra.settings import Settings
from urjanetra.store.db import make_engine
from urjanetra.store.tables import channel, reading_1min, truth_label, waste_event

HOUR = 3600
MINUTE = 60
MONDAY, SUNDAY = 1, 7
BASIC_RULES = {"W-AIR-BREAK", "W-IDLE"}
CHRONIC_RULES = {
    "W-AIR-LEAK",
    "W-HOLD",
    "W-LID",
    "W-PART",
    "W-PEAK",
    "W-IDLE",
    "W-PUMP",
    "W-LIGHT",
}


@pytest.fixture
def plant() -> PlantConfig:
    return load_plant_config()


@pytest.fixture
def tariff() -> TariffConfig:
    return load_tariff_config()


def add_minutes(conn: Connection, code: str, first_ts: int, minutes: int, kw: float) -> None:
    channel_id = conn.execute(select(channel.c.id).where(channel.c.code == code)).scalar_one()
    conn.execute(
        insert(reading_1min),
        [{"channel_id": channel_id, "ts": first_ts + m * MINUTE, "kw": kw} for m in range(minutes)],
    )


def draft(rule_code: str, end_ts: int | None, kwh_per_day: float = 10.0) -> WasteEventDraft:
    return WasteEventDraft(
        rule_code=rule_code,
        channel="AIR",
        start_ts=1000,
        detected_ts=1900,
        end_ts=end_ts,
        kwh_per_day=kwh_per_day,
        inr_per_day=kwh_per_day * 7.5,
        confidence="high",
        evidence={"kw": 19.0},
    )


def test_store_events_extends_open_event(conn: Connection) -> None:
    first = store_events(conn, [draft("W-AIR-BREAK", None)])
    extended = store_events(conn, [draft("W-AIR-BREAK", 2800, kwh_per_day=12.0)])
    second = store_events(conn, [draft("W-AIR-BREAK", None)])

    rows = conn.execute(select(waste_event).order_by(waste_event.c.id)).mappings().all()
    assert extended == first
    assert second != first
    assert [(row["end_ts"], row["kwh_per_day"]) for row in rows] == [(2800, 12.0), (None, 10.0)]


def test_air_break_across_windows(
    conn: Connection, plant: PlantConfig, tariff: TariffConfig
) -> None:
    day_start = day_start_ts(MONDAY)
    add_minutes(conn, "AIR", day_start + 9 * HOUR + 30 * MINUTE, 30, 23.0)
    add_minutes(conn, "AIR", day_start + 10 * HOUR, 30, 19.0)  # the 10:00 break
    add_minutes(conn, "AIR", day_start + 10 * HOUR + 30 * MINUTE, 30, 23.0)

    for minute in (0, 15, 30, 45):
        window_start = day_start + 10 * HOUR + minute * MINUTE
        drafts = evaluate_rules(conn, None, plant, tariff, window_start, window_start + 15 * MINUTE)
        store_events(conn, drafts)

    events = conn.execute(select(waste_event)).mappings().all()
    assert len(events) == 1
    event = events[0]
    assert event["rule_code"] == "W-AIR-BREAK"
    assert event["start_ts"] == day_start + 10 * HOUR
    # Running for 15 minutes is enough, so the rule fires at 10:15.
    assert event["detected_ts"] == day_start + 10 * HOUR + 15 * MINUTE
    assert event["end_ts"] == day_start + 10 * HOUR + 30 * MINUTE
    # The three 30-minute breaks of a working day add up to 1.5 hours.
    assert event["kwh_per_day"] == pytest.approx(19.0 * 1.5)


def test_idle_on_non_working_day(
    conn: Connection, plant: PlantConfig, tariff: TariffConfig
) -> None:
    six = day_start_ts(SUNDAY) + 6 * HOUR
    add_minutes(conn, "SAND", six, 30, 15.0)

    drafts = evaluate_rules(conn, None, plant, tariff, six, six + HOUR)

    assert [(d.rule_code, d.channel) for d in drafts] == [("W-IDLE", "SAND")]
    assert drafts[0].detected_ts == six + 10 * MINUTE
    assert drafts[0].end_ts == six + 30 * MINUTE
    assert drafts[0].kwh_per_day == pytest.approx(15.0 * 24)


@pytest.fixture(scope="module")
def story_conn(demo_story: Path) -> Iterator[Connection]:
    engine = make_engine(demo_story)
    with engine.connect() as connection:
        yield connection
    engine.dispose()


def rules_detected(conn: Connection, before_ts: int) -> set[str]:
    rows = conn.execute(
        select(waste_event.c.rule_code).where(waste_event.c.detected_ts < before_ts)
    )
    return set(rows.scalars())


@pytest.mark.slow
def test_learning_phase_basic_only(story_conn: Connection) -> None:
    assert rules_detected(story_conn, day_start_ts(8)) == {"W-AIR-BREAK"}
    assert rules_detected(story_conn, day_start_ts(29)) <= BASIC_RULES


@pytest.mark.slow
def test_air_break_timing(story_conn: Connection) -> None:
    sunday = day_start_ts(SUNDAY)
    detected = story_conn.execute(
        select(waste_event.c.detected_ts).where(
            waste_event.c.rule_code == "W-AIR-BREAK", waste_event.c.start_ts == sunday
        )
    ).scalar_one()

    assert detected <= sunday + 15 * MINUTE


@pytest.mark.slow
def test_e4_timing(story_conn: Connection) -> None:
    six = day_start_ts(49) + 6 * HOUR
    sand_id = story_conn.execute(select(channel.c.id).where(channel.c.code == "SAND")).scalar_one()
    detected = story_conn.execute(
        select(waste_event.c.detected_ts).where(
            waste_event.c.rule_code == "W-IDLE",
            waste_event.c.channel_id == sand_id,
            waste_event.c.start_ts >= six,
            waste_event.c.start_ts < day_start_ts(50),
        )
    ).scalar_one()

    assert six < detected <= six + 30 * MINUTE


def true_kwh_per_day(conn: Connection, first_day: int, last_day: int) -> dict[str, float]:
    rows = conn.execute(
        select(truth_label.c.code, truth_label.c.true_kwh).where(
            truth_label.c.kind == "loss",
            truth_label.c.start_ts >= day_start_ts(first_day),
            truth_label.c.start_ts < day_start_ts(last_day + 1),
        )
    ).all()
    days = last_day - first_day + 1
    totals: dict[str, float] = {}
    for code, kwh in rows:
        totals[code] = totals.get(code, 0.0) + kwh / days
    return totals


@pytest.mark.slow
def test_chronic_losses_found(
    story_conn: Connection, plant: PlantConfig, tariff: TariffConfig
) -> None:
    day_29 = day_start_ts(29)
    refs = learn_references(story_conn, plant)
    # The estimates when the fixes are first proposed, before any is approved: the daily
    # rules run at the start of day 29 over days 22-28, the leak share is measured in day 29's
    # first production hour, and the break estimate comes from Saturday's (day 27) 18:00 break.
    windows = [
        (day_29 - HOUR, day_29),
        (day_29 + 3 * HOUR, day_29 + 4 * HOUR),
        (day_start_ts(27) + 18 * HOUR, day_start_ts(27) + 19 * HOUR),
    ]
    drafts = [d for w in windows for d in evaluate_rules(story_conn, refs, plant, tariff, *w)]
    estimate = {(d.rule_code, d.channel): d.kwh_per_day for d in drafts}
    # The true waste before any fix, on the working days of the week the estimates look at.
    truth = true_kwh_per_day(story_conn, 22, 27)

    assert rules_detected(story_conn, day_start_ts(32)) >= CHRONIC_RULES
    found = {
        "L1": estimate["W-AIR-LEAK", "AIR"] + estimate["W-AIR-BREAK", "AIR"],
        "L2": estimate["W-HOLD", None] + estimate["W-LID", None] + estimate["W-PART", None],
        "L3": estimate["W-PEAK", None],
        "L4": estimate["W-IDLE", None] + estimate["W-PUMP", "PUMP"],
        "L5": estimate["W-LIGHT", "MISC"],
    }
    for loss, kwh in found.items():
        assert kwh == pytest.approx(truth[loss], rel=0.25), loss


@pytest.mark.slow
def test_events_endpoint(demo_story: Path, tmp_path: Path) -> None:
    shutil.copyfile(demo_story, tmp_path / "story.sqlite")
    app = create_app(Settings(data_dir=tmp_path, frontend_dist=tmp_path / "no-frontend"))
    six = day_start_ts(49) + 6 * HOUR

    with TestClient(app) as client:
        client.post("/api/sim/seek", json={"day": 49, "time": "06:45"})
        response = client.get("/api/events", params={"from": day_start_ts(49)})

    assert response.status_code == 200, response.text
    sand_idle = [e for e in response.json() if (e["rule_code"], e["channel"]) == ("W-IDLE", "SAND")]
    assert len(sand_idle) == 1
    assert six < sand_idle[0]["detected_ts"] <= six + 30 * MINUTE
    # The sand plant is still running at 06:45, so the event is open at that time.
    assert sand_idle[0]["end_ts"] is None
