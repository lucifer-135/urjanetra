"""Reactive power, power factor and kVA demand.

Indian DISCOMs bill most factories for their maximum demand in kVA, the highest 15-minute
average of the month, and several (Maharashtra since 2020) bill energy in kVAh. Both grow when
the power factor falls, even if the kW and kWh stay the same.
"""

import math
from collections.abc import Sequence

BLOCK_MINUTES = 15


def reactive_kvar(kw: float, pf: float) -> float:
    """The reactive power drawn with `kw` of active power at power factor `pf`."""
    return kw * math.tan(math.acos(pf))


def power_factor(kwh: float, kvarh: float) -> float:
    """The average power factor of active and reactive energy; 1.0 when both are zero."""
    total = math.hypot(kwh, kvarh)
    return 1.0 if total == 0 else kwh / total


def apparent_kva(kw: float, kvar: float) -> float:
    return math.hypot(kw, kvar)


def projected_block_kva(minutes_kva: Sequence[float]) -> float:
    """The kVA demand a 15-minute block will record if its latest minute's load continues.

    `minutes_kva` holds the block's minutes so far, oldest first.
    """
    if not minutes_kva:
        raise ValueError("a block needs at least one minute to project its demand")
    remaining = BLOCK_MINUTES - len(minutes_kva)
    return (sum(minutes_kva) + minutes_kva[-1] * remaining) / BLOCK_MINUTES
