"""The edge gateway (ARCHITECTURE.md section 6.2).

Every minute it polls each meter, checks the readings against its local alarm rules and stores
them as one batch in the outbox. A flush then publishes the waiting batches, oldest first. A
batch leaves the outbox only once the broker has acknowledged it, so a lost link delays readings
but never drops them, and local alarms keep working while the link is down.
"""

import logging
import math
import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol

from urjanetra.domain.batch import IngestBatch, PowerReading
from urjanetra.domain.config import PlantConfig
from urjanetra.domain.time import day_index, is_break, is_working_day, to_plant_time
from urjanetra.edge.modbus_meter import MeterReadError
from urjanetra.edge.outbox import Outbox
from urjanetra.edge.registers import decode_float32

logger = logging.getLogger(__name__)

MINUTE = 60
# Batches read from the outbox at a time while flushing.
FLUSH_CHUNK = 50
# The same wait as the server's W-AIR-BREAK rule, so a compressor that is still stopping at the
# start of a break does not set the alarm off.
AIR_OFF_DUTY_MIN = 15


class Meter(Protocol):
    @property
    def channel(self) -> str: ...

    def read_power_registers(self) -> Sequence[int]:
        """The two registers holding total active power; raises `MeterReadError`."""
        ...

    def read_reactive_registers(self) -> Sequence[int]:
        """The two registers holding total reactive power; raises `MeterReadError`."""
        ...


class Publisher(Protocol):
    def publish(self, payload: bytes) -> None:
        """Send one batch and return once the broker acknowledges it; raise `ConnectionError`
        if it cannot be sent."""
        ...


@dataclass(frozen=True)
class LocalAlarm:
    code: str
    channel: str
    # When the condition began, and when it had lasted long enough to raise the alarm.
    since_ts: int
    ts: int
    kw: float
    message: str


class LocalAlarms:
    """Alarm rules the gateway runs itself, so the shop floor is warned without the server.

    The prototype records and logs each alarm; a real gateway would also switch a stack light or
    a buzzer. The rule: the compressor (AIR) running above its running level during a break or on
    a non-working day for 15 minutes, raised once for each such run.
    """

    def __init__(self, plant: PlantConfig) -> None:
        self._plant = plant
        self._air_since: int | None = None
        self._air_alarmed = False
        self.raised: list[LocalAlarm] = []

    def check(self, readings: Sequence[PowerReading]) -> list[LocalAlarm]:
        air = next((reading for reading in readings if reading.channel == "AIR"), None)
        # A missing reading ends the run: without it the gateway cannot tell that it went on.
        if air is None or not self._air_off_duty_running(air):
            self._air_since = None
            self._air_alarmed = False
            return []
        if self._air_since is None:
            self._air_since = air.ts
        if self._air_alarmed or air.ts - self._air_since < (AIR_OFF_DUTY_MIN - 1) * MINUTE:
            return []

        self._air_alarmed = True
        alarm = LocalAlarm(
            code="W-AIR-BREAK",
            channel="AIR",
            since_ts=self._air_since,
            ts=air.ts,
            kw=air.kw,
            message=_air_message(self._air_since, air.kw),
        )
        logger.warning("Local alarm %s: %s", alarm.code, alarm.message)
        self.raised.append(alarm)
        return [alarm]

    def _air_off_duty_running(self, air: PowerReading) -> bool:
        off_duty = is_break(air.ts, self._plant) or not is_working_day(day_index(air.ts))
        return off_duty and air.kw > self._plant.waste_rules.air_running_kw


def _air_message(since_ts: int, kw: float) -> str:
    since = to_plant_time(since_ts).strftime("%H:%M")
    situation = (
        "during the break" if is_working_day(day_index(since_ts)) else "on a non-working day"
    )
    return f"The compressor is running {situation} (since {since}): {kw:.1f} kW."


class Gateway:
    def __init__(
        self,
        meters: Sequence[Meter],
        outbox: Outbox,
        publisher: Publisher,
        alarms: LocalAlarms,
    ) -> None:
        self._meters = meters
        self._outbox = outbox
        self._publisher = publisher
        self._alarms = alarms

    def poll_once(self, ts: int) -> None:
        """Read every meter for the minute starting at `ts` and store the readings as a batch."""
        if ts % MINUTE != 0:
            raise ValueError(f"poll time {ts} is not on a whole minute")
        readings: list[PowerReading] = []
        for meter in self._meters:
            reading = _read(meter, ts)
            if reading is not None:
                readings.append(reading)
        self._alarms.check(readings)
        if readings:
            self._outbox.append(IngestBatch(readings=tuple(readings)))

    def flush(self) -> int:
        """Publish waiting batches oldest first; return how many the broker acknowledged."""
        sent = 0
        while items := self._outbox.oldest(FLUSH_CHUNK):
            for item in items:
                try:
                    self._publisher.publish(item.payload)
                except ConnectionError as error:
                    logger.info("Broker unreachable, batches stay in the outbox: %s", error)
                    return sent
                # Removed only after the acknowledgement. A crash in between sends the batch
                # again, which ingestion ignores because it skips readings it already has.
                self._outbox.remove([item.id])
                sent += 1
        return sent


def _read(meter: Meter, ts: int) -> PowerReading | None:
    """One meter's reading, or None (logged) when the meter cannot give a usable value."""
    try:
        kw = decode_float32(meter.read_power_registers())
    except MeterReadError as error:
        logger.warning("No %s reading at %d: %s", meter.channel, ts, error)
        return None
    # Ingestion rejects a whole batch with a negative reading, which would keep the batch in the
    # outbox for ever, and a NaN or infinity would spoil the server's sums. Such a value is left
    # out here instead.
    if not math.isfinite(kw) or kw < 0:
        logger.warning("Ignored %s reading %r kW at %d", meter.channel, kw, ts)
        return None
    return PowerReading(meter.channel, ts, kw, _read_kvar(meter, ts))


def _read_kvar(meter: Meter, ts: int) -> float | None:
    """The meter's reactive power, or None (logged): the active power is still worth keeping."""
    try:
        kvar = decode_float32(meter.read_reactive_registers())
    except MeterReadError as error:
        logger.warning("No %s reactive power at %d: %s", meter.channel, ts, error)
        return None
    if not math.isfinite(kvar):
        logger.warning("Ignored %s reactive power %r kVAr at %d", meter.channel, kvar, ts)
        return None
    return kvar


def run_gateway(
    gateway: Gateway, clock: Callable[[], int], stop: threading.Event, idle_s: float = 0.05
) -> None:
    """Poll once for each new minute on the plant's clock, then flush; until `stop` is set.

    The emulated plant runs faster than real time, so the gateway follows the meters' clock
    rather than its own. It polls as soon as a new minute shows, long before the next one.
    """
    last_ts: int | None = None
    while not stop.is_set():
        try:
            ts = clock()
        except MeterReadError as error:
            logger.warning("Cannot read the plant clock: %s", error)
            stop.wait(1.0)
            continue
        if ts == last_ts:
            stop.wait(idle_s)
            continue
        if last_ts is not None and ts > last_ts + MINUTE:
            logger.warning("Missed %d minutes before %d", (ts - last_ts) // MINUTE - 1, ts)
        gateway.poll_once(ts)
        sent = gateway.flush()
        # One batch a minute is the normal flow; more means a backlog went out after a break.
        if sent > 1:
            logger.info("Sent %d batches that waited in the outbox", sent)
        last_ts = ts
