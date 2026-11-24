import pytest
from sqlalchemy import Connection, insert, select

from urjanetra.analytics.rules import WasteEventDraft, evaluate_rules, store_events
from urjanetra.domain.config import load_plant_config, load_tariff_config
from urjanetra.domain.time import day_start_ts
from urjanetra.store.tables import channel, reading_1min, waste_event

HOUR = 3600
MINUTE = 60
MONDAY = 1
TEN = day_start_ts(MONDAY) + 10 * HOUR
# Solar hours: 0.8 times the normal price of 7.50.
SOLAR_PRICE = 6.0


def add_incomer(conn: Connection, first_ts: int, values: list[tuple[float, float]]) -> None:
    """One incomer reading a minute from `first_ts`, as (kW, kVAr) pairs."""
    channel_id = conn.execute(select(channel.c.id).where(channel.c.code == "INC")).scalar_one()
    conn.execute(
        insert(reading_1min),
        [
            {"channel_id": channel_id, "ts": first_ts + m * MINUTE, "kw": kw, "kvar": kvar}
            for m, (kw, kvar) in enumerate(values)
        ],
    )


def rules(conn: Connection, start_ts: int, end_ts: int, code: str) -> list[WasteEventDraft]:
    drafts = evaluate_rules(conn, None, load_plant_config(), load_tariff_config(), start_ts, end_ts)
    return [draft for draft in drafts if draft.rule_code == code]


def test_low_power_factor_over_a_loaded_hour(conn: Connection) -> None:
    add_incomer(conn, TEN, [(800.0, 400.0)] * 60)

    (found,) = evaluate_power_factor(conn)

    pf = 800 / (800**2 + 400**2) ** 0.5
    assert found.channel == "INC"
    assert found.detected_ts == TEN + HOUR
    assert found.end_ts is None
    assert found.evidence["power_factor"] == pytest.approx(pf)
    # The hour's 800 kWh are the last day's energy; kVAh billing charges for kWh / PF.
    extra_kvah = 800 * (1 / pf - 1 / 0.99)
    assert found.evidence["extra_kvah_per_day"] == pytest.approx(extra_kvah)
    assert found.inr_per_day == pytest.approx(extra_kvah * SOLAR_PRICE)
    assert found.kwh_per_day == 0.0


def evaluate_power_factor(conn: Connection) -> list[WasteEventDraft]:
    return rules(conn, TEN + 45 * MINUTE, TEN + HOUR, "W-PF")


def test_a_corrected_power_factor_closes_the_event(conn: Connection) -> None:
    add_incomer(conn, TEN, [(800.0, 400.0)] * 60)
    store_events(conn, rules(conn, TEN + 45 * MINUTE, TEN + HOUR, "W-PF"))
    add_incomer(conn, TEN + HOUR, [(800.0, 100.0)] * 60)

    store_events(conn, rules(conn, TEN + 105 * MINUTE, TEN + 2 * HOUR, "W-PF"))

    (event,) = conn.execute(select(waste_event)).mappings().all()
    assert event["rule_code"] == "W-PF"
    assert event["end_ts"] == TEN + 2 * HOUR


def test_a_lightly_loaded_hour_is_not_judged(conn: Connection) -> None:
    # Twenty loaded minutes are too few to judge the power factor.
    add_incomer(conn, TEN, [(800.0, 400.0)] * 20 + [(100.0, 80.0)] * 40)

    assert evaluate_power_factor(conn) == []


def test_demand_warning_before_the_block_ends(conn: Connection) -> None:
    # 900 kVA for six minutes, then 1,150 kVA (920 kW and 690 kVAr) from 10:06.
    add_incomer(conn, TEN, [(900.0, 0.0)] * 6 + [(920.0, 690.0)] * 9)

    (found,) = rules(conn, TEN, TEN + 15 * MINUTE, "W-KVA")

    # From 10:06 the block heads for (6 x 900 + 9 x 1,150) / 15 = 1,050 kVA, above 1,000.
    assert found.channel == "INC"
    assert found.start_ts == TEN
    assert found.detected_ts == TEN + 7 * MINUTE
    assert found.end_ts == TEN + 15 * MINUTE
    assert found.evidence["projected_kva"] == pytest.approx(1050.0)
    assert found.evidence["target_kva"] == pytest.approx(1000.0)
    # Each kVA of the month's maximum above the target costs the demand charge.
    assert found.evidence["extra_charge_inr"] == pytest.approx(50.0 * 400)


def test_no_demand_warning_once_the_load_has_dropped(conn: Connection) -> None:
    # Two furnaces overlap for four minutes, then one stops. From the fifth minute the block
    # heads for about 1,007 kVA, but the present load (900 kVA) is under the target, so cutting
    # load now would change little.
    add_incomer(conn, TEN, [(1300.0, 0.0)] * 4 + [(900.0, 0.0)] * 3)

    assert rules(conn, TEN, TEN + 7 * MINUTE, "W-KVA") == []


def test_no_demand_warning_under_the_target(conn: Connection) -> None:
    add_incomer(conn, TEN, [(950.0, 135.0)] * 15)

    assert rules(conn, TEN, TEN + 15 * MINUTE, "W-KVA") == []


def test_the_first_minutes_of_a_block_are_too_few_to_project(conn: Connection) -> None:
    # A short burst at the start of a block would project 1,432 kVA from one minute, but the
    # block ends at about 820 kVA.
    add_incomer(conn, TEN, [(1300.0, 600.0)] * 4 + [(600.0, 0.0)] * 11)

    assert rules(conn, TEN, TEN + 15 * MINUTE, "W-KVA") == []
