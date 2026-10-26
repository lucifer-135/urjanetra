from collections.abc import Callable
from datetime import date, time

import numpy as np
import pytest

from urjanetra.domain.config import BreakConfig, load_plant_config
from urjanetra.domain.time import (
    ShiftKey,
    day_index,
    day_indices,
    day_start_ts,
    is_break,
    is_working_day,
    minute_of_day,
    minutes_of_day,
    shift_bounds,
    shift_of,
)

PlantTs = Callable[[int, int, int, int, int], int]


@pytest.mark.parametrize(
    ("hour", "minute", "expected"),
    [
        (5, 59, ShiftKey(date(2026, 1, 4), "C")),
        (6, 0, ShiftKey(date(2026, 1, 5), "A")),
        (13, 59, ShiftKey(date(2026, 1, 5), "A")),
        (14, 0, ShiftKey(date(2026, 1, 5), "B")),
        (22, 0, ShiftKey(date(2026, 1, 5), "C")),
        (23, 59, ShiftKey(date(2026, 1, 5), "C")),
    ],
)
def test_shift_boundaries(plant_ts: PlantTs, hour: int, minute: int, expected: ShiftKey) -> None:
    assert shift_of(plant_ts(2026, 1, 5, hour, minute)) == expected


def test_shift_bounds(plant_ts: PlantTs) -> None:
    assert shift_bounds(ShiftKey(date(2026, 1, 5), "A")) == (
        plant_ts(2026, 1, 5, 6, 0),
        plant_ts(2026, 1, 5, 14, 0),
    )
    assert shift_bounds(ShiftKey(date(2026, 1, 5), "C")) == (
        plant_ts(2026, 1, 5, 22, 0),
        plant_ts(2026, 1, 6, 6, 0),
    )


def test_day_index(plant_ts: PlantTs) -> None:
    assert day_index(plant_ts(2026, 1, 5, 0, 0)) == 1
    assert day_index(plant_ts(2026, 4, 26, 23, 59)) == 112


def test_day_start_ts(plant_ts: PlantTs) -> None:
    assert day_start_ts(1) == plant_ts(2026, 1, 5, 0, 0)
    assert all(day_index(day_start_ts(day)) == day for day in range(1, 113))


def test_is_working_day() -> None:
    assert is_working_day(6) is True
    assert is_working_day(7) is False


@pytest.mark.parametrize(
    ("hour", "minute", "expected"),
    [(10, 0, True), (10, 29, True), (10, 30, False), (2, 15, True)],
)
def test_breaks(plant_ts: PlantTs, hour: int, minute: int, expected: bool) -> None:
    plant = load_plant_config()

    assert is_break(plant_ts(2026, 1, 5, hour, minute), plant) is expected


@pytest.mark.parametrize(
    ("day", "hour", "minute", "expected"),
    [(5, 23, 40, False), (5, 23, 50, True), (6, 0, 10, True), (6, 0, 15, False)],
)
def test_a_break_across_midnight(
    plant_ts: PlantTs, day: int, hour: int, minute: int, expected: bool
) -> None:
    # No configured break crosses midnight yet, but a plant could have one at 23:45.
    late_break = BreakConfig(start=time(23, 45), minutes=30)
    plant = load_plant_config().model_copy(update={"breaks": (late_break,)})

    assert is_break(plant_ts(2026, 1, day, hour, minute), plant) is expected


def test_array_helpers_match_scalar_ones(plant_ts: PlantTs) -> None:
    stamps = [
        plant_ts(2026, 1, 5, 0, 0),
        plant_ts(2026, 1, 11, 23, 59),
        plant_ts(2026, 4, 26, 6, 1),
    ]

    days = day_indices(np.array(stamps))
    minutes = minutes_of_day(np.array(stamps))

    assert days.tolist() == [day_index(ts) for ts in stamps]
    assert minutes.tolist() == [minute_of_day(ts) for ts in stamps]
