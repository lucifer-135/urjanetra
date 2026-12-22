import re
from collections.abc import Callable
from pathlib import Path

import pytest
import yaml
from sqlalchemy import Connection, select

from urjanetra.analytics.rules import WasteEventDraft, store_events
from urjanetra.domain.time import day_start_ts
from urjanetra.runtime.story import SeedReport
from urjanetra.store.db import make_engine
from urjanetra.store.tables import alert, channel, event_log, waste_event
from urjanetra.workflow.alerts import (
    REPLY_KINDS,
    TemplateError,
    create_alert,
    handle_reply,
    parse_reply_text,
    render,
    send_alerts,
)
from urjanetra.workflow.decisions import Actor, RecStatus, decide, status_as_of
from urjanetra.workflow.recommend import Finding

ALERTS_DIR = Path(__file__).parents[2] / "src/urjanetra/config/alerts"
DAY_40 = day_start_ts(40)
HOUR = 3600
PLACEHOLDER = re.compile(r"{(\w+)}")


def placeholders(path: Path) -> dict[str, set[str]]:
    templates = yaml.safe_load(path.read_text(encoding="utf-8"))["templates"]
    return {key: set(PLACEHOLDER.findall(text)) for key, text in templates.items()}


def test_templates_match() -> None:
    english, hindi = placeholders(ALERTS_DIR / "en.yaml"), placeholders(ALERTS_DIR / "hi.yaml")

    assert set(english) == set(hindi)
    for key in english:
        assert english[key] == hindi[key], key


def test_render_needs_every_placeholder() -> None:
    with pytest.raises(TemplateError, match="kw"):
        render("left_running", "en", {"machine": "AIR", "situation": "break", "since": "10:05"})


def test_render_formats_numbers() -> None:
    values = {
        "machine": "AIR",
        "situation": "break",
        "since": "10:05",
        "kw": 22.0,
        "inr_per_day": 70.4,
    }

    text = render("left_running", "en", values)

    assert "compressor" in text
    assert "22 kW" in text
    assert "₹70" in text


def test_a_recommendation_without_an_energy_saving_does_not_promise_zero() -> None:
    values = {"action": "A10", "machine": "M-SAND", "kwh_per_day": 0.0, "inr_per_day": 0.0}

    english = render("recommendation_for_approval", "en", values)
    hindi = render("recommendation_for_approval", "hi", values)

    assert "no energy saving is counted" in english
    assert "0 kWh" not in english + hindi
    assert english.endswith("Reply 1 to approve, 2 to reject, 3 to decide later.")


def test_every_message_that_asks_for_a_reply_takes_one() -> None:
    templates = yaml.safe_load((ALERTS_DIR / "en.yaml").read_text(encoding="utf-8"))["templates"]
    asks = {key for key, text in templates.items() if "Reply 1" in text}

    # This one is another wording of recommendation_for_approval, not a type of its own.
    assert asks - {"recommendation_without_saving"} == set(REPLY_KINDS)


def approval_alert(
    conn: Connection, propose: Callable[..., int], role: str = "supervisor"
) -> tuple[int, int]:
    rec_id = propose()
    values = {"action": "A3", "machine": "PLANT", "kwh_per_day": 440.0, "inr_per_day": 3300.0}
    alert_id = create_alert(
        conn,
        alert_type="recommendation_for_approval",
        recipient_role=role,
        values=values,
        ts=DAY_40,
        recommendation_id=rec_id,
    )
    return rec_id, alert_id


def test_reply_approve_uses_same_path(conn: Connection, propose: Callable[..., int]) -> None:
    rec_id, alert_id = approval_alert(conn, propose)

    outcome = handle_reply(conn, alert_id, "1", DAY_40 + HOUR)

    assert outcome == "approved"
    assert status_as_of(conn, rec_id, DAY_40 + HOUR) is RecStatus.APPROVED
    row = conn.execute(select(alert).where(alert.c.id == alert_id)).mappings().one()
    assert (row["reply_code"], row["reply_ts"]) == ("1", DAY_40 + HOUR)


def test_a_reply_is_recorded_as_the_person_who_sent_it(
    conn: Connection, propose: Callable[..., int]
) -> None:
    # The owner also receives the guardrail's request to revert a change and may answer it.
    rec_id, alert_id = approval_alert(conn, propose, role="owner")

    handle_reply(conn, alert_id, "1", DAY_40 + HOUR)

    decided_by = conn.execute(
        select(event_log.c.actor_role, event_log.c.actor_name)
        .where(
            event_log.c.entity_type == "recommendation",
            event_log.c.entity_id == rec_id,
            event_log.c.event_type == "status_changed",
        )
        .order_by(event_log.c.id.desc())
        .limit(1)
    ).one()
    assert tuple(decided_by) == ("owner", "Owner (reply by message)")


def test_guardrail_drift_goes_to_the_supervisor_and_the_owner(
    conn: Connection, propose: Callable[..., int]
) -> None:
    revert = Finding(
        action_code="A11",
        target=None,
        source_type="guardrail",
        source_id=1,
        params={},
        expected_kwh_per_day=0.0,
        expected_inr_per_day=0.0,
        evidence={"reject_rate": 0.056, "reject_reference": 0.040, "window_days": 5.0},
    )
    propose(revert)

    send_alerts(conn, DAY_40 + HOUR)

    roles = conn.execute(
        select(alert.c.recipient_role).where(alert.c.type == "guardrail_drift").order_by(alert.c.id)
    ).scalars()
    assert list(roles) == ["supervisor", "owner"]


def test_an_apfc_repair_request_states_the_power_factor(
    conn: Connection, propose: Callable[..., int]
) -> None:
    repair = Finding(
        action_code="A12",
        target="INC",
        source_type="waste_event",
        source_id=1,
        params={},
        expected_kwh_per_day=0.0,
        expected_inr_per_day=5400.0,
        evidence={"power_factor": 0.886, "target_power_factor": 0.99},
    )
    propose(repair)

    send_alerts(conn, DAY_40 + HOUR)

    (body,) = conn.execute(
        select(alert.c.body).where(alert.c.type == "power_factor_for_approval")
    ).scalars()
    assert "main incomer has fallen to 0.89" in body
    assert "₹5,400 per day" in body
    assert "Reply 1 to approve" in body


def demand_event(detected_ts: int) -> WasteEventDraft:
    block_start = detected_ts - detected_ts % (15 * 60)
    return WasteEventDraft(
        rule_code="W-KVA",
        channel="INC",
        start_ts=block_start,
        detected_ts=detected_ts,
        end_ts=block_start + 15 * 60,
        kwh_per_day=0.0,
        inr_per_day=0.0,
        confidence="high",
        evidence={
            "projected_kva": 1061.0,
            "target_kva": 1000.0,
            "kw": 950.0,
            "kvar": 470.0,
            "extra_charge_inr": 24_400.0,
        },
    )


def test_demand_warnings_go_out_at_most_once_an_hour(conn: Connection) -> None:
    ten = day_start_ts(88) + 10 * HOUR
    store_events(conn, [demand_event(ten + 7 * 60), demand_event(ten + 22 * 60)])

    send_alerts(conn, ten + HOUR)

    rows = conn.execute(
        select(alert.c.recipient_role, alert.c.body).where(alert.c.type == "demand_warning")
    ).all()
    assert [row.recipient_role for row in rows] == ["supervisor", "operator"]
    english = rows[0].body
    assert "in the 15 minutes to 10:15" in english
    assert "1,061 kVA" in english and "₹24,400" in english
    # The furnace operator reads Hindi.
    assert "माँग की चेतावनी" in rows[1].body


def test_reply_reject_needs_reason(conn: Connection, propose: Callable[..., int]) -> None:
    rec_id, alert_id = approval_alert(conn, propose)

    outcome = handle_reply(conn, alert_id, "2", DAY_40 + HOUR)

    assert outcome == "reason_needed"
    assert status_as_of(conn, rec_id, DAY_40 + HOUR) is RecStatus.PROPOSED


def test_reply_after_decided(conn: Connection, propose: Callable[..., int]) -> None:
    rec_id, alert_id = approval_alert(conn, propose)
    decide(conn, rec_id, "approve", Actor("supervisor", "Supervisor"), DAY_40 + HOUR)

    outcome = handle_reply(conn, alert_id, "2", DAY_40 + 2 * HOUR, reason="Too risky.")

    assert outcome == "already_decided"
    assert status_as_of(conn, rec_id, DAY_40 + 2 * HOUR) is RecStatus.APPROVED


@pytest.mark.slow
def test_left_running_alert_timing(full_seed: SeedReport) -> None:
    six = day_start_ts(49) + 6 * HOUR
    engine = make_engine(full_seed.story_path)
    with engine.connect() as connection:
        sent = connection.execute(
            select(alert.c.sent_ts, alert.c.recipient_role, alert.c.language)
            .join(waste_event, waste_event.c.id == alert.c.waste_event_id)
            .join(channel, channel.c.id == waste_event.c.channel_id)
            .where(
                alert.c.type == "left_running",
                channel.c.code == "SAND",
                alert.c.sent_ts >= six,
                alert.c.sent_ts < day_start_ts(50),
            )
        ).all()
    engine.dispose()

    assert len(sent) == 1
    sent_ts, role, language = sent[0]
    assert sent_ts <= six + 30 * 60
    # Operators get their alerts in Hindi.
    assert (role, language) == ("operator", "hi")


@pytest.mark.parametrize(
    ("text", "parsed"),
    [
        ("1", ("1", None)),
        (" 3 ", ("3", None)),
        ("2 The crew is short.", ("2", "The crew is short.")),
        ("12", None),
        ("4", None),
        ("yes", None),
        ("", None),
    ],
)
def test_parse_reply_text(text: str, parsed: tuple[str, str | None] | None) -> None:
    assert parse_reply_text(text) == parsed
