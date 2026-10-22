"""Machine health from wireless motor tags (ARCHITECTURE.md section 6.8).

Each motor is compared with its own first 4 weeks. Every day gives a median of vibration, of
bearing temperature rise per kW of load and of motor power while running; the reference is the
median of those daily medians over days 1-28, with their scaled median absolute deviation
(MAD × 1.4826) as the scale, but at least 3% of the median so that normal day-to-day noise
stays at full health. The combined z is the larger of the vibration and temperature z: bearing temperature rises with the load, so it is taken per kW, and motor
power follows the load the machine drives (air demand, sand batches), so a ruptured hose would
otherwise mark a healthy compressor as failing. The power z is kept as evidence.
"""

import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import Literal

import numpy as np
import numpy.typing as npt
from sqlalchemy import Connection, func, select

from urjanetra.domain.time import (
    LEARNING_DAYS,
    ShiftKey,
    day_date,
    day_indices,
    day_start_ts,
    shift_of,
)
from urjanetra.store.tables import motor, motor_reading, reading_1min, shift_production

FloatArray = npt.NDArray[np.float64]
HealthState = Literal["learning", "healthy", "watch", "warning", "alarm"]

# A motor drawing more than this is running; tags of a stopped motor only show background.
RUNNING_KW = 2.0
TAG_SECONDS = 600
MAD_SCALE = 1.4826
# A change smaller than 3% of a motor's normal level is not a sign of wear.
MIN_SCALE_SHARE = 0.03
FULL_HEALTH_Z, ZERO_HEALTH_Z = 2.0, 10.0
HEALTHY_SCORE, WATCH_SCORE = 80.0, 60.0
TREND_DAYS = 7
RISING_MM_S_PER_DAY = 1e-9
WARNING_DAYS_TO_ALARM = 14.0
# Health uses the latest day the motor ran, looking back at most this many days.
RUNNING_LOOKBACK_DAYS = 7


@dataclass(frozen=True)
class HealthyRef:
    motor_id: str
    # Median of the daily medians, and the scale of their day-to-day spread.
    vib_median: float
    vib_scale: float
    # Bearing temperature above ambient, per kW the motor draws.
    rise_per_kw_median: float
    rise_per_kw_scale: float
    kw_median: float
    kw_scale: float


@dataclass(frozen=True)
class MotorHealth:
    motor_id: str
    day: int
    score: float | None
    state: HealthState
    days_to_alarm: float | None
    z: float | None
    evidence: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class _Running:
    """A motor's tag readings while running, with the load and ambient at each one."""

    ts: npt.NDArray[np.int64]
    vib: FloatArray
    rise_per_kw: FloatArray
    kw: FloatArray


def learn_healthy(
    conn: Connection, motor_id: str, first_day: int = 1, last_day: int = LEARNING_DAYS
) -> HealthyRef:
    """The motor's normal daily vibration, temperature rise per kW and power, from these days."""
    running = _running(conn, motor_id, day_start_ts(first_day), day_start_ts(last_day + 1))
    by_day = _daily(running)
    if len(by_day) < 2:
        raise ValueError(f"cannot learn the healthy state of {motor_id}: it ran on too few days")

    def daily_medians(values: str) -> FloatArray:
        return np.array([float(np.median(getattr(day, values))) for day in by_day.values()])

    vib, rise, kw = (_reference(daily_medians(name)) for name in ("vib", "rise_per_kw", "kw"))
    return HealthyRef(
        motor_id=motor_id,
        vib_median=vib[0],
        vib_scale=vib[1],
        rise_per_kw_median=rise[0],
        rise_per_kw_scale=rise[1],
        kw_median=kw[0],
        kw_scale=kw[1],
    )


def score_from_z(z: float) -> float:
    """100 up to z = 2, 0 from z = 10, linear in between."""
    share = (ZERO_HEALTH_Z - z) / (ZERO_HEALTH_Z - FULL_HEALTH_Z)
    return 100.0 * min(1.0, max(0.0, share))


def days_to_alarm(daily_vibration: Sequence[float], alarm_mm_s: float) -> float | None:
    """Days until the alarm level on a least-squares line through the last 7 daily medians.

    None when the line is not rising, or when there are fewer than 2 days to fit.
    """
    recent = list(daily_vibration)[-TREND_DAYS:]
    if len(recent) < 2:
        return None
    slope = float(np.polyfit(np.arange(len(recent)), recent, 1)[0])
    # A flat series fits a slope of about 1e-17 rather than exactly 0.
    if slope <= RISING_MM_S_PER_DAY:
        return None
    return max(0.0, (alarm_mm_s - recent[-1]) / slope)


def health_for_day(
    conn: Connection, ref: HealthyRef | None, motor_id: str, day: int
) -> MotorHealth:
    """The motor's health at the end of `day`, from the latest day it ran."""
    if ref is None or day <= LEARNING_DAYS:
        return MotorHealth(motor_id, day, None, "learning", None, None)
    alarm_mm_s = conn.execute(select(motor.c.alarm_mm_s).where(motor.c.id == motor_id)).scalar_one()
    first_day = day - 2 * TREND_DAYS + 1
    running = _running(conn, motor_id, day_start_ts(first_day), day_start_ts(day + 1))
    by_day = _daily(running)
    recent_days = [d for d in by_day if d > day - RUNNING_LOOKBACK_DAYS]
    if not recent_days:
        # The motor has not run for a week, so there is no new evidence about it.
        return MotorHealth(motor_id, day, None, "healthy", None, None)

    latest = by_day[max(recent_days)]
    z_vib = (float(np.median(latest.vib)) - ref.vib_median) / ref.vib_scale
    z_rise = (float(np.median(latest.rise_per_kw)) - ref.rise_per_kw_median) / ref.rise_per_kw_scale
    z_kw = (float(np.median(latest.kw)) - ref.kw_median) / ref.kw_scale
    z = max(z_vib, z_rise)
    score = score_from_z(z)
    vib_median = float(np.median(latest.vib))
    remaining = days_to_alarm([float(np.median(by_day[d].vib)) for d in sorted(by_day)], alarm_mm_s)
    if vib_median >= alarm_mm_s:
        state: HealthState = "alarm"
    elif score < WATCH_SCORE or (remaining is not None and remaining <= WARNING_DAYS_TO_ALARM):
        state = "warning"
    elif score < HEALTHY_SCORE:
        state = "watch"
    else:
        state = "healthy"
    return MotorHealth(
        motor_id=motor_id,
        day=day,
        score=score,
        state=state,
        days_to_alarm=remaining,
        z=z,
        evidence={
            "vib_median_mm_s": vib_median,
            "z_vibration": z_vib,
            "z_temperature": z_rise,
            "z_power": z_kw,
            "running_day": float(max(recent_days)),
        },
    )


def health_row(health: MotorHealth) -> dict[str, object]:
    """The motor_health row for a day's assessment."""
    return {
        "motor_id": health.motor_id,
        "date": day_date(health.day).isoformat(),
        "health_score": health.score,
        "state": health.state,
        "days_to_alarm": health.days_to_alarm,
        "evidence_json": json.dumps(health.evidence),
    }


def _running(conn: Connection, motor_id: str, start_ts: int, end_ts: int) -> _Running:
    """Tag readings in [start_ts, end_ts) taken while the motor ran."""
    tags = conn.execute(
        select(motor_reading.c.ts, motor_reading.c.vib_mm_s, motor_reading.c.temp_c)
        .where(
            motor_reading.c.motor_id == motor_id,
            motor_reading.c.ts >= start_ts,
            motor_reading.c.ts < end_ts,
        )
        .order_by(motor_reading.c.ts)
    ).all()
    # A tag covers the 10 minutes from its timestamp; the motor's power over them is its load.
    slot = (reading_1min.c.ts - reading_1min.c.ts % TAG_SECONDS).label("slot")
    channel_id = select(motor.c.channel_id).where(motor.c.id == motor_id).scalar_subquery()
    load = dict(
        conn.execute(
            select(slot, func.avg(reading_1min.c.kw))
            .where(
                reading_1min.c.channel_id == channel_id,
                reading_1min.c.ts >= start_ts,
                reading_1min.c.ts < end_ts,
            )
            .group_by(slot)
        ).all()
    )
    ambient = _ambient_by_shift(conn, start_ts, end_ts)
    stamps: list[int] = []
    vibration: list[float] = []
    rise_per_kw: list[float] = []
    loads: list[float] = []
    for ts, vib, temp in tags:
        kw = load.get(ts)
        shift_ambient = ambient.get(shift_of(ts))
        # Readings before the shift's weather is recorded, or while stopped, are left out.
        if kw is None or kw <= RUNNING_KW or shift_ambient is None:
            continue
        stamps.append(ts)
        vibration.append(vib)
        rise_per_kw.append((temp - shift_ambient) / kw)
        loads.append(kw)
    return _Running(
        ts=np.array(stamps, dtype=np.int64),
        vib=np.array(vibration, dtype=float),
        rise_per_kw=np.array(rise_per_kw, dtype=float),
        kw=np.array(loads, dtype=float),
    )


def _ambient_by_shift(conn: Connection, start_ts: int, end_ts: int) -> dict[ShiftKey, float]:
    """Mean ambient temperature of each recorded shift around [start_ts, end_ts)."""
    first, last = shift_of(start_ts).date, shift_of(end_ts - 1).date
    rows = conn.execute(
        select(
            shift_production.c.date, shift_production.c.shift, shift_production.c.ambient_c
        ).where(shift_production.c.date.between(first.isoformat(), last.isoformat()))
    ).all()
    return {ShiftKey(date.fromisoformat(d), s): ambient for d, s, ambient in rows}


def _daily(running: _Running) -> dict[int, _Running]:
    """Running readings grouped by simulated day."""
    days = day_indices(running.ts)
    return {
        int(day): _Running(
            running.ts[days == day],
            running.vib[days == day],
            running.rise_per_kw[days == day],
            running.kw[days == day],
        )
        for day in np.unique(days)
    }


def _reference(daily_medians: FloatArray) -> tuple[float, float]:
    """Median of the daily medians, and their scaled MAD (at least 3% of the median)."""
    median = float(np.median(daily_medians))
    spread = MAD_SCALE * float(np.median(np.abs(daily_medians - median)))
    scale = max(spread, MIN_SCALE_SHARE * abs(median))
    if scale == 0:
        raise ValueError("the daily readings are all zero, so their spread cannot be learned")
    return median, scale
