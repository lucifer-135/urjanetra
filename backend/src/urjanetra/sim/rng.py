"""Seeded random streams for the plant simulator.

Each kind of randomness has its own stream, seeded from (seed, day, stream). A decision can then
never shift the draws of another stream, so a run with decisions and the counterfactual run
without them see the same production plan, weather and meter noise (DECISIONS.md D02).
"""

from enum import IntEnum

import numpy as np


class Stream(IntEnum):
    PRODUCTION = 1
    WEATHER = 2
    HEAT_PRACTICE = 3
    EVENTS = 4
    QUALITY = 5
    AUX_LOADS = 6
    MOTOR_TAGS = 7
    # Its own stream, so adding scrap grades left every other heat draw unchanged.
    SCRAP = 8
    # Meter noise uses METER_NOISE_BASE plus the channel's position: one stream per channel.
    METER_NOISE_BASE = 100
    # Reactive power noise, one stream per channel, apart from the active power streams.
    REACTIVE_NOISE_BASE = 200


def rng_for(seed: int, day: int, stream: int) -> np.random.Generator:
    return np.random.default_rng([seed, day, stream])
