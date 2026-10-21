"""Time-of-Day tariff slots and prices."""

from enum import StrEnum

from urjanetra.domain.config import TariffConfig
from urjanetra.domain.time import minute_of_day, minutes_since_midnight


class TariffSlot(StrEnum):
    PEAK = "peak"
    SOLAR = "solar"
    NORMAL = "normal"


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
