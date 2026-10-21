import numpy as np
import pytest

from urjanetra.sim.weather import ambient_c

SEED = 42


def mean_over(days: range) -> float:
    return float(np.mean([ambient_c(day, SEED).mean() for day in days]))


def test_weather_seasonal() -> None:
    assert mean_over(range(1, 8)) == pytest.approx(22, abs=1.5)
    assert mean_over(range(106, 113)) == pytest.approx(31, abs=1.5)


def test_daily_cycle_peaks_mid_afternoon() -> None:
    profile = ambient_c(30, SEED)

    assert len(profile) == 1440
    assert 14 * 60 <= int(np.argmax(profile)) <= 16 * 60
    assert profile.max() - profile.min() == pytest.approx(10, abs=2)
