"""Plant time: the only module that converts between stored timestamps and plant time.

Timestamps are UTC Unix seconds. The plant runs on Asia/Kolkata time (UTC+05:30, no daylight
saving), and shifts, breaks and tariff slots are all defined in plant time (DECISIONS.md D23).
"""

import datetime as dt
from typing import NamedTuple
from zoneinfo import ZoneInfo

import numpy as np
import numpy.typing as npt

from urjanetra.domain.config import PlantConfig, ShiftName

PLANT_TZ = ZoneInfo("Asia/Kolkata")
SIM_DAY_1 = dt.date(2026, 1, 5)
# Weeks 1-4 are the learning phase in which the baseline is recorded (PRD.md section 5).
LEARNING_DAYS = 28

# Fixed shift pattern of the model plant (PRD.md section 7.2).
_SHIFT_A_START = dt.time(6, 0)
_SHIFT_B_START = dt.time(14, 0)
_SHIFT_C_START = dt.time(22, 0)
_SHIFT_SECONDS = 8 * 3600
_DAY_SECONDS = 24 * 3600
_DAY_MINUTES = 24 * 60
_SUNDAY = 6


class ShiftKey(NamedTuple):
    date: dt.date
    shift: ShiftName


def to_plant_time(ts: int) -> dt.datetime:
    return dt.datetime.fromtimestamp(ts, tz=PLANT_TZ)


def minutes_since_midnight(clock: dt.time) -> int:
    return clock.hour * 60 + clock.minute


def minute_of_day(ts: int) -> int:
    """Minutes since plant-time midnight for a timestamp."""
    return minutes_since_midnight(to_plant_time(ts).time())


def day_index(ts: int) -> int:
    """Simulated day number containing the timestamp; day 1 is SIM_DAY_1."""
    return (to_plant_time(ts).date() - SIM_DAY_1).days + 1


def day_date(day: int) -> dt.date:
    """Plant date of a simulated day."""
    return SIM_DAY_1 + dt.timedelta(days=day - 1)


def day_start_ts(day: int) -> int:
    """Timestamp of plant-time midnight at the start of a simulated day."""
    day_date = SIM_DAY_1 + dt.timedelta(days=day - 1)
    return int(dt.datetime.combine(day_date, dt.time(0, 0), tzinfo=PLANT_TZ).timestamp())


def day_indices(ts: npt.NDArray[np.int64]) -> npt.NDArray[np.int64]:
    """day_index for an array of timestamps. Plant time has no daylight saving."""
    return (ts - day_start_ts(1)) // _DAY_SECONDS + 1


def minutes_of_day(ts: npt.NDArray[np.int64]) -> npt.NDArray[np.int64]:
    """minute_of_day for an array of timestamps. Plant time has no daylight saving."""
    return (ts - day_start_ts(1)) % _DAY_SECONDS // 60


def is_working_day(day: int) -> bool:
    """Monday to Saturday are working days; Sunday is the weekly off."""
    return (SIM_DAY_1 + dt.timedelta(days=day - 1)).weekday() != _SUNDAY


def shift_of(ts: int) -> ShiftKey:
    local = to_plant_time(ts)
    clock = local.time()
    if clock < _SHIFT_A_START:
        # Shift C runs from 22:00 to 06:00 and belongs to the date on which it started.
        return ShiftKey(local.date() - dt.timedelta(days=1), "C")
    if clock < _SHIFT_B_START:
        return ShiftKey(local.date(), "A")
    if clock < _SHIFT_C_START:
        return ShiftKey(local.date(), "B")
    return ShiftKey(local.date(), "C")


def shift_bounds(shift: ShiftKey) -> tuple[int, int]:
    """Start and end timestamps of a shift; shift C ends at 06:00 on the next date."""
    start_clock = {"A": _SHIFT_A_START, "B": _SHIFT_B_START, "C": _SHIFT_C_START}[shift.shift]
    start = int(dt.datetime.combine(shift.date, start_clock, tzinfo=PLANT_TZ).timestamp())
    return start, start + _SHIFT_SECONDS


def is_break(ts: int, plant: PlantConfig) -> bool:
    minute = minute_of_day(ts)
    for brk in plant.breaks:
        # Counting from the break's start around the clock also covers a break past midnight.
        if (minute - minutes_since_midnight(brk.start)) % _DAY_MINUTES < brk.minutes:
            return True
    return False
