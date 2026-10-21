from collections.abc import Callable
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest


@pytest.fixture
def plant_ts() -> Callable[[int, int, int, int, int], int]:
    """Turn a plant wall-clock time (Asia/Kolkata) into UTC Unix seconds."""
    plant_tz = ZoneInfo("Asia/Kolkata")

    def make(year: int, month: int, day: int, hour: int, minute: int) -> int:
        return int(datetime(year, month, day, hour, minute, tzinfo=plant_tz).timestamp())

    return make
