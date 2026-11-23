from collections.abc import Callable

import pytest

from urjanetra.domain.config import load_tariff_config, load_tariff_presets
from urjanetra.domain.tariff import TariffSlot, day_segments, price_inr_per_kwh, slot_of

PlantTs = Callable[[int, int, int, int, int], int]


@pytest.mark.parametrize(
    ("hour", "minute", "expected"),
    [
        (5, 59, TariffSlot.NORMAL),
        (6, 0, TariffSlot.PEAK),
        (8, 59, TariffSlot.PEAK),
        (9, 0, TariffSlot.SOLAR),
        (16, 59, TariffSlot.SOLAR),
        (17, 0, TariffSlot.NORMAL),
        (18, 0, TariffSlot.PEAK),
        (21, 59, TariffSlot.PEAK),
        (22, 0, TariffSlot.NORMAL),
    ],
)
def test_slot_of(plant_ts: PlantTs, hour: int, minute: int, expected: TariffSlot) -> None:
    tariff = load_tariff_config()

    assert slot_of(plant_ts(2026, 1, 5, hour, minute), tariff) is expected


def test_day_segments() -> None:
    segments = day_segments(load_tariff_config())

    assert [(s.slot, s.start_minute, s.end_minute) for s in segments] == [
        (TariffSlot.NORMAL, 0, 360),
        (TariffSlot.PEAK, 360, 540),
        (TariffSlot.SOLAR, 540, 1020),
        (TariffSlot.NORMAL, 1020, 1080),
        (TariffSlot.PEAK, 1080, 1320),
        (TariffSlot.NORMAL, 1320, 1440),
    ]


def test_a_peak_window_that_ends_at_midnight(plant_ts: PlantTs) -> None:
    odisha = next(preset for preset in load_tariff_presets() if preset.id == "odisha").tariff

    assert slot_of(plant_ts(2026, 1, 5, 23, 45), odisha) is TariffSlot.PEAK
    assert slot_of(plant_ts(2026, 1, 5, 0, 0), odisha) is TariffSlot.NORMAL
    assert [(s.slot, s.start_minute, s.end_minute) for s in day_segments(odisha)] == [
        (TariffSlot.NORMAL, 0, 480),
        (TariffSlot.SOLAR, 480, 960),
        (TariffSlot.NORMAL, 960, 1080),
        (TariffSlot.PEAK, 1080, 1440),
    ]


def test_prices() -> None:
    tariff = load_tariff_config()

    assert price_inr_per_kwh(TariffSlot.PEAK, tariff) == pytest.approx(9.00)
    assert price_inr_per_kwh(TariffSlot.SOLAR, tariff) == pytest.approx(6.00)
    assert price_inr_per_kwh(TariffSlot.NORMAL, tariff) == pytest.approx(7.50)
