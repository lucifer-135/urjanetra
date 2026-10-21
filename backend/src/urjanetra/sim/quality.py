"""Casting quality: the share of castings rejected at inspection."""

from dataclasses import dataclass

from urjanetra.domain.config import PlantConfig
from urjanetra.sim.heats import FurnacePractice
from urjanetra.sim.rng import Stream, rng_for

# Holding time is when SG iron chemistry is checked and corrected. Cutting the holding
# target below this limit raises SG rejects (event E5, the guardrail test in PRD.md section 5).
SHORT_HOLD_LIMIT_MIN = 14.0
SG_REJECT_RATE_SHORT_HOLD = 0.08


@dataclass(frozen=True)
class RejectRates:
    grey: float
    sg: float


def reject_rates(day: int, practice: FurnacePractice, plant: PlantConfig, seed: int) -> RejectRates:
    """Reject rates by alloy for one day, sharing one day-to-day offset."""
    offset = float(rng_for(seed, day, Stream.QUALITY).normal(0.0, plant.reject_rate_sd))
    usual = max(0.0, plant.reject_rate_mean + offset)
    if practice.hold_mean_min < SHORT_HOLD_LIMIT_MIN:
        return RejectRates(grey=usual, sg=max(0.0, SG_REJECT_RATE_SHORT_HOLD + offset))
    return RejectRates(grey=usual, sg=usual)
