"""The emulated plant for the edge demo: the simulator, live, behind emulated Modbus meters.

The plant runs faster than real time, one simulated minute every `minute_seconds`, and shows each
minute's readings on the meters (ARCHITECTURE.md section 6.2). It keeps its usual habits, with no
approved actions, so the compressor stays on in breaks and the gateway's local alarm goes off.
"""

import asyncio
import logging
from collections.abc import Sequence

from urjanetra.domain.config import PlantConfig
from urjanetra.domain.time import to_plant_time
from urjanetra.edge.modbus_meter import EmulatedMeter, serve_meters
from urjanetra.sim.effects import behaviour_for
from urjanetra.sim.engine import PlantSimulator

logger = logging.getLogger(__name__)

MINUTE = 60
HOUR = 3600


class PlantFeed:
    """Writes the simulated readings of one minute at a time into the meters."""

    def __init__(
        self, meters: Sequence[EmulatedMeter], simulator: PlantSimulator, plant: PlantConfig
    ) -> None:
        self._meters = meters
        self._simulator = simulator
        self._plant = plant
        self._hour_start: int | None = None
        self._kw: dict[tuple[str, int], float] = {}
        self._kvar: dict[tuple[str, int], float] = {}

    def write_minute(self, ts: int) -> None:
        hour_start = ts - ts % HOUR
        if hour_start != self._hour_start:
            # Simulated an hour at a time: one call per minute would redo the day's set-up.
            behaviour = behaviour_for({}, [], self._plant, hour_start)
            window = self._simulator.simulate_window(hour_start, hour_start + HOUR, behaviour)
            self._kw = {
                (reading.channel, reading.ts): reading.kw for reading in window.batch.readings
            }
            self._kvar = {
                (reading.channel, reading.ts): reading.kvar or 0.0
                for reading in window.batch.readings
            }
            self._hour_start = hour_start
        for meter in self._meters:
            meter.set_kw(self._kw[meter.channel, ts])
            meter.set_kvar(self._kvar[meter.channel, ts])
        # The clocks change last. Requests are served on the same event loop, between calls, so
        # a gateway that sees the new minute always reads that minute's values.
        for meter in self._meters:
            meter.set_clock(ts)


async def run_plant(
    meters: Sequence[EmulatedMeter],
    feed: PlantFeed,
    start_ts: int,
    minute_seconds: float,
    host: str,
) -> None:
    """Serve the meters and advance the plant one minute every `minute_seconds`, until cancelled."""
    await asyncio.gather(serve_meters(meters, host), _advance(feed, start_ts, minute_seconds))


async def _advance(feed: PlantFeed, start_ts: int, minute_seconds: float) -> None:
    loop = asyncio.get_running_loop()
    ts = start_ts
    # Each minute is due at a fixed time from the start, so slow minutes do not add up to drift.
    due = loop.time()
    while True:
        feed.write_minute(ts)
        if ts == start_ts or ts % (15 * MINUTE) == 0:
            logger.info("Plant time %s", to_plant_time(ts).strftime("%A %d %B %H:%M"))
        ts += MINUTE
        due += minute_seconds
        await asyncio.sleep(max(0.0, due - loop.time()))
