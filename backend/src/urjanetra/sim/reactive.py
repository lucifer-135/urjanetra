"""Reactive power of the simulated plant: each load's own, and the incomer's after the APFC panel.

Each load draws reactive power at its group's natural power factor (plant.yaml). The APFC panel
at the incomer switches capacitors in to bring the plant up to its target power factor; when
some of its correction fails (event E6), the incomer carries the rest.
"""

import math

import numpy as np
import numpy.typing as npt

from urjanetra.domain.config import PlantConfig

FloatArray = npt.NDArray[np.float64]


def reactive_minutes(
    true_kw: dict[str, FloatArray], apfc_working_share: float, plant: PlantConfig
) -> dict[str, FloatArray]:
    """kVAr for each minute of each channel in `true_kw`, including the incomer."""
    power = plant.power
    group = {channel.code: channel.group for channel in plant.channels}
    kvar = {
        code: kw * math.tan(math.acos(power.natural_power_factor[group[code]]))
        for code, kw in true_kw.items()
        if code != "INC"
    }
    load_kvar = np.sum(list(kvar.values()), axis=0)
    target_kvar = true_kw["INC"] * math.tan(math.acos(power.apfc_target_power_factor))
    correction = apfc_working_share * np.clip(load_kvar - target_kvar, 0.0, None)
    kvar["INC"] = load_kvar - correction
    return kvar
