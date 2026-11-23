from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import Connection, insert, select

from urjanetra.analytics.kpis import SHIFT_KPI_COLUMNS, period_summary, sec, shift_kpis
from urjanetra.domain.config import PlantConfig, load_plant_config, load_tariff_config
from urjanetra.domain.tariff import slot_of
from urjanetra.domain.time import LEARNING_DAYS, SIM_DAY_1, day_start_ts
from urjanetra.store.db import make_engine
from urjanetra.store.tables import channel, heat, interval_15min, shift_energy, shift_production

HOUR = 3600
SATURDAY, SUNDAY = 6, 7


def day_date(day: int) -> date:
    return SIM_DAY_1 + timedelta(days=day - 1)


def add_shift(
    conn: Connection,
    day: int,
    shift: str,
    liquid_t: float = 0.0,
    good_t: float = 0.0,
    rejected_t: float = 0.0,
    incomer_kwh: float = 0.0,
    furnace_kwh: float = 0.0,
    furnace_peak_kwh: float = 0.0,
) -> None:
    key = {"date": day_date(day).isoformat(), "shift": shift}
    conn.execute(
        insert(shift_production).values(
            **key,
            planned_t=liquid_t,
            liquid_t=liquid_t,
            good_castings_t=good_t,
            rejected_t=rejected_t,
            sg_share=0.0,
            ambient_c=30.0,
        )
    )
    for group_code, kwh, peak_kwh in (
        ("incomer", incomer_kwh, furnace_peak_kwh),
        ("furnace", furnace_kwh, furnace_peak_kwh),
    ):
        conn.execute(
            insert(shift_energy).values(
                **key,
                group_code=group_code,
                kwh=kwh,
                peak_kwh=peak_kwh,
                solar_kwh=0.0,
                normal_kwh=kwh - peak_kwh,
                cost_inr=kwh * 7.5,
            )
        )


def add_interval(conn: Connection, code: str, ts_start: int, kwh: float) -> None:
    channel_id = conn.execute(select(channel.c.id).where(channel.c.code == code)).scalar_one()
    conn.execute(
        insert(interval_15min).values(
            channel_id=channel_id,
            ts_start=ts_start,
            kwh=kwh,
            kw_avg=kwh * 4,
            kw_max=kwh * 4,
            tariff_slot=slot_of(ts_start, load_tariff_config()).value,
        )
    )


def add_heat(conn: Connection, heat_id: str, start_ts: int, tap_ts: int, liquid_t: float) -> None:
    conn.execute(
        insert(heat).values(
            id=heat_id,
            furnace_code="F1",
            alloy="grey",
            charge_t=liquid_t,
            liquid_t=liquid_t,
            start_ts=start_ts,
            melt_min=(tap_ts - start_ts) // 60,
            hold_min=0,
            lid_open_min=0,
            tap_ts=tap_ts,
            kwh=700.0 * liquid_t,
            tap_temp_c=1500.0,
            scrap_grade="rusty",
        )
    )


@pytest.fixture
def plant() -> PlantConfig:
    return load_plant_config()


def test_sec_zero_tonnes(conn: Connection, plant: PlantConfig) -> None:
    for shift in "ABC":
        add_shift(conn, SATURDAY, shift, liquid_t=4.0, incomer_kwh=3600.0)
        add_shift(conn, SUNDAY, shift, incomer_kwh=50.0)

    frame = shift_kpis(conn, plant, SATURDAY, SUNDAY)

    assert sec(500.0, 0.0) is None
    assert sec(500.0, 2.0) == 250.0
    sunday = frame[frame["date"] == day_date(SUNDAY)]
    saturday = frame[frame["date"] == day_date(SATURDAY)]
    assert len(sunday) == 3
    assert sunday["sec_plant"].isna().all()
    assert saturday["sec_plant"].tolist() == [900.0, 900.0, 900.0]


def test_shift_kpi_columns(conn: Connection, plant: PlantConfig) -> None:
    add_shift(conn, SATURDAY, "A", liquid_t=4.0, good_t=2.7, rejected_t=0.3, incomer_kwh=3000.0)
    add_shift(conn, SATURDAY, "B", liquid_t=5.0, furnace_kwh=2000.0, furnace_peak_kwh=500.0)
    add_shift(conn, SATURDAY, "C")
    add_shift(conn, SUNDAY, "C")

    frame = shift_kpis(conn, plant, SATURDAY, SUNDAY).set_index("shift", drop=False)

    assert list(frame.columns) == SHIFT_KPI_COLUMNS
    saturday = frame[frame["date"] == day_date(SATURDAY)]
    # Shift C runs 22:00-06:00, so only 2 of Saturday's and 6 of Sunday's shift C hours work.
    assert saturday["working"].tolist() == [1.0, 1.0, 0.25]
    assert frame[frame["date"] == day_date(SUNDAY)]["working"].tolist() == [0.75]
    # Saturday's 9 t are moulded evenly over its 2.25 working shifts.
    assert saturday["moulding_t"].tolist() == pytest.approx([4.0, 4.0, 1.0])
    shift_a, shift_b = saturday.loc["A"], saturday.loc["B"]
    assert shift_a["reject_rate"] == pytest.approx(0.1)
    assert shift_a["energy_per_good_t"] == pytest.approx(3000.0 / 2.7)
    assert shift_a["kg_co2"] == pytest.approx(3000.0 * 0.727)
    assert shift_b["peak_share"] == pytest.approx(0.25)
    assert shift_b["sec_furnace"] == pytest.approx(400.0)
    assert pd.isna(shift_b["reject_rate"])


def test_shift_kpis_until(conn: Connection, plant: PlantConfig) -> None:
    for shift in "ABC":
        add_shift(conn, SATURDAY, shift, liquid_t=3.0)

    frame = shift_kpis(conn, plant, SATURDAY, SATURDAY, until_ts=day_start_ts(SATURDAY) + 22 * HOUR)

    assert frame["shift"].tolist() == ["A", "B"]


def test_melt_tonnes(conn: Connection, plant: PlantConfig) -> None:
    add_shift(conn, 1, "A", liquid_t=1.0)
    add_shift(conn, 1, "B")
    # Charged at 13:00 and tapped at 15:00, so half the heat's time is in each shift.
    add_heat(conn, "H1", day_start_ts(1) + 13 * HOUR, day_start_ts(1) + 15 * HOUR, 1.0)
    add_heat(conn, "H2", day_start_ts(1) + 21 * HOUR, day_start_ts(1) + 23 * HOUR, 1.0)

    frame = shift_kpis(conn, plant, 1, 1)
    before_tap = shift_kpis(conn, plant, 1, 1, until_ts=day_start_ts(1) + 14 * HOUR)

    assert frame["melt_t"].tolist() == pytest.approx([0.5, 0.5 + 0.5])
    # Heat H1 has not been tapped by 14:00, so its tonnes are not known yet.
    assert before_tap["melt_t"].tolist() == [0.0]


def test_cost_known_day(conn: Connection, plant: PlantConfig) -> None:
    day_start = day_start_ts(1)
    for hour in (7, 10, 23):  # peak, solar and normal hours
        add_interval(conn, "INC", day_start + hour * HOUR, 1.0)

    summary = period_summary(conn, plant, load_tariff_config(), day_start, day_start_ts(2))

    assert summary.kwh_total == pytest.approx(3.0)
    assert summary.cost_inr == pytest.approx(9.00 + 6.00 + 7.50)


def test_co2(conn: Connection, plant: PlantConfig) -> None:
    add_interval(conn, "INC", day_start_ts(1) + 10 * HOUR, 1000.0)

    summary = period_summary(conn, plant, load_tariff_config(), day_start_ts(1), day_start_ts(2))

    assert summary.kg_co2 == pytest.approx(727.0)


def test_summary_counts_finished_periods(conn: Connection, plant: PlantConfig) -> None:
    day_start = day_start_ts(1)
    add_interval(conn, "INC", day_start + 13 * HOUR, 100.0)
    add_shift(conn, 1, "A", liquid_t=5.0, good_t=3.6, rejected_t=0.4, incomer_kwh=4000.0)

    at_13_03 = day_start + 13 * HOUR + 3 * 60
    mid_interval = period_summary(conn, plant, load_tariff_config(), day_start, at_13_03)
    after_shift = period_summary(
        conn, plant, load_tariff_config(), day_start, day_start + 14 * HOUR
    )

    # 13:03 is inside both the 13:00 interval and shift A, so neither is counted yet.
    assert mid_interval.kwh_total == 0.0
    assert mid_interval.reject_rate is None
    assert mid_interval.sec_plant is None
    assert after_shift.kwh_total == pytest.approx(100.0)
    assert after_shift.reject_rate == pytest.approx(0.1)
    assert after_shift.energy_per_good_t == pytest.approx(4000.0 / 3.6)


@pytest.mark.slow
def test_baseline_month_kpis(demo_story: Path) -> None:
    engine = make_engine(demo_story)
    with engine.connect() as connection:
        summary = period_summary(
            connection,
            load_plant_config(),
            load_tariff_config(),
            day_start_ts(1),
            day_start_ts(LEARNING_DAYS + 1),
        )
    engine.dispose()

    assert summary.sec_plant == pytest.approx(928.0, abs=25.0)
    assert summary.peak_share == pytest.approx(0.30, abs=0.04)
    assert summary.reject_rate is not None
