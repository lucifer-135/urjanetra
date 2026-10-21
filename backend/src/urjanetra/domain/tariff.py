"""Time-of-Day tariff slots and prices."""

from dataclasses import dataclass
from enum import StrEnum

from urjanetra.domain.config import TariffConfig
from urjanetra.domain.time import minute_of_day, minutes_since_midnight

MINUTES_PER_DAY = 24 * 60


class TariffSlot(StrEnum):
    PEAK = "peak"
    SOLAR = "solar"
    NORMAL = "normal"


@dataclass(frozen=True)
class TariffSegment:
    slot: TariffSlot
    start_minute: int
    end_minute: int


def day_segments(tariff: TariffConfig) -> list[TariffSegment]:
    """The whole plant day split into tariff segments, with normal hours filling the gaps."""
    segments = []
    cursor = 0
    for window in sorted(tariff.windows, key=lambda w: w.start):
        start, end = minutes_since_midnight(window.start), minutes_since_midnight(window.end)
        if start > cursor:
            segments.append(TariffSegment(TariffSlot.NORMAL, cursor, start))
        segments.append(TariffSegment(TariffSlot(window.slot), start, end))
        cursor = end
    if cursor < MINUTES_PER_DAY:
        segments.append(TariffSegment(TariffSlot.NORMAL, cursor, MINUTES_PER_DAY))
    return segments


def slot_of(ts: int, tariff: TariffConfig) -> TariffSlot:
    """Tariff slot for a timestamp. Times outside every configured window are normal."""
    minute = minute_of_day(ts)
    for window in tariff.windows:
        if minutes_since_midnight(window.start) <= minute < minutes_since_midnight(window.end):
            return TariffSlot(window.slot)
    return TariffSlot.NORMAL


def price_inr_per_kwh(slot: TariffSlot, tariff: TariffConfig) -> float:
    match slot:
        case TariffSlot.PEAK:
            return tariff.normal_inr_per_kwh * tariff.peak_multiplier
        case TariffSlot.SOLAR:
            return tariff.normal_inr_per_kwh * tariff.solar_multiplier
        case TariffSlot.NORMAL:
            return tariff.normal_inr_per_kwh
