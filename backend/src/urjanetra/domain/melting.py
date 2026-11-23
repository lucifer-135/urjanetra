"""Tapping temperature and scrap grade: two causes of extra melting energy in an induction furnace.

Superheat is metal tapped hotter than the alloy needs. Liquid iron's specific heat is about
0.85 kJ per kg per °C, so every degree above target costs about 0.236 kWh per tonne.

Rusty or oily scrap melts with more energy than clean scrap, because the oxide and dirt must
be heated and slagged off. The plant's melting energy per tonne (plant.yaml) is the average
over its usual scrap mix, so the factors below average to 1.0 over that mix. The mix and the
factors are team assumptions from vendor and foundry guidance, not measurements.
"""

from typing import Literal

from urjanetra.domain.config import Alloy

ScrapGrade = Literal["clean", "mixed", "rusty"]

# The lowest tapping temperature each alloy's pouring needs.
TAP_TARGET_C: dict[Alloy, float] = {"grey": 1460.0, "sg": 1500.0}
SUPERHEAT_KWH_PER_T_C = 0.236

SCRAP_SHARE: dict[ScrapGrade, float] = {"clean": 0.3, "mixed": 0.5, "rusty": 0.2}
SCRAP_ENERGY_FACTOR: dict[ScrapGrade, float] = {"clean": 0.97, "mixed": 1.0, "rusty": 1.045}


# A heat of the rustiest scrap, tapped 20 °C (two standard deviations) hotter than usual, needs
# this much more melting energy than an average heat, at about 620 kWh per tonne.
LONGEST_MELT_FACTOR = max(SCRAP_ENERGY_FACTOR.values()) + 20 * SUPERHEAT_KWH_PER_T_C / 620


def superheat_kwh(charge_t: float, alloy: Alloy, tap_temp_c: float) -> float:
    """The melting energy spent heating the metal above the alloy's target temperature."""
    return max(0.0, tap_temp_c - TAP_TARGET_C[alloy]) * SUPERHEAT_KWH_PER_T_C * charge_t
