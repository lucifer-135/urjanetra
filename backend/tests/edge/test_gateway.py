import threading
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

import pytest

from urjanetra.domain.batch import decode_batch
from urjanetra.domain.config import load_plant_config
from urjanetra.domain.time import day_start_ts
from urjanetra.edge.gateway import Gateway, LocalAlarms, Meter, run_gateway
from urjanetra.edge.modbus_meter import EmulatedMeter, MeterReadError
from urjanetra.edge.outbox import Outbox

MINUTE = 60
POWER_ADDRESS = 3059
REACTIVE_ADDRESS = 3067
CLOCK_ADDRESS = 1836
# Day 2 (Tuesday 6 January 2026) is a working day; its morning break runs 10:00-10:30.
BREAK_START = day_start_ts(2) + 10 * 3600
AFTER_BREAK = day_start_ts(2) + 11 * 3600


class FakeBroker:
    """Stands in for the MQTT broker: acknowledges each batch, or raises while it is down."""

    def __init__(self, outbox: Outbox) -> None:
        self.outbox = outbox
        self.down = False
        self.received: list[bytes] = []
        self.waiting_in_outbox: list[bool] = []

    def publish(self, payload: bytes) -> None:
        if self.down:
            raise ConnectionError("The broker is unreachable.")
        # Recorded before the acknowledgement, to show the batch had not left the outbox yet.
        waiting = [item.payload for item in self.outbox.oldest(100)]
        self.waiting_in_outbox.append(payload in waiting)
        self.received.append(payload)


class SilentMeter:
    channel = "PUMP"

    def read_power_registers(self) -> Sequence[int]:
        raise MeterReadError("The PUMP meter did not answer.")

    def read_reactive_registers(self) -> Sequence[int]:
        raise MeterReadError("The PUMP meter did not answer.")


@dataclass
class Rig:
    gateway: Gateway
    outbox: Outbox
    broker: FakeBroker
    alarms: LocalAlarms
    air: EmulatedMeter


@pytest.fixture
def rig(tmp_path: Path) -> Iterator[Rig]:
    air = EmulatedMeter(
        "AIR", 5023, POWER_ADDRESS, CLOCK_ADDRESS, reactive_address=REACTIVE_ADDRESS
    )
    sand = EmulatedMeter(
        "SAND", 5024, POWER_ADDRESS, CLOCK_ADDRESS, reactive_address=REACTIVE_ADDRESS
    )
    air.set_kw(22.0)
    air.set_kvar(15.0)
    sand.set_kw(15.0)
    sand.set_kvar(10.0)
    outbox = Outbox(tmp_path / "outbox.sqlite")
    broker = FakeBroker(outbox)
    alarms = LocalAlarms(load_plant_config())
    yield Rig(Gateway([air, sand], outbox, broker, alarms), outbox, broker, alarms, air)
    outbox.close()


def poll_minutes(rig: Rig, start_ts: int, minutes: int) -> None:
    for minute in range(minutes):
        rig.gateway.poll_once(start_ts + minute * MINUTE)


def waiting_minutes(outbox: Outbox) -> list[int]:
    return [decode_batch(item.payload).readings[0].ts for item in outbox.oldest(100)]


def test_poll_reads_every_meter_into_one_batch(rig: Rig) -> None:
    rig.gateway.poll_once(AFTER_BREAK)

    (item,) = rig.outbox.oldest(10)
    readings = decode_batch(item.payload).readings
    assert [(r.channel, r.ts) for r in readings] == [("AIR", AFTER_BREAK), ("SAND", AFTER_BREAK)]
    assert [r.kw for r in readings] == pytest.approx([22.0, 15.0], abs=1e-5)
    assert [r.kvar for r in readings] == pytest.approx([15.0, 10.0], abs=1e-5)


def test_outbox_keeps_on_failure(rig: Rig) -> None:
    rig.broker.down = True
    poll_minutes(rig, AFTER_BREAK, 3)

    assert rig.gateway.flush() == 0
    assert rig.broker.received == []
    assert waiting_minutes(rig.outbox) == [AFTER_BREAK + m * MINUTE for m in range(3)]


def test_flush_in_order(rig: Rig) -> None:
    rig.broker.down = True
    poll_minutes(rig, AFTER_BREAK, 3)
    rig.gateway.flush()

    rig.broker.down = False
    sent = rig.gateway.flush()

    assert sent == 3
    sent_minutes = [decode_batch(payload).readings[0].ts for payload in rig.broker.received]
    assert sent_minutes == [AFTER_BREAK + m * MINUTE for m in range(3)]
    assert rig.broker.waiting_in_outbox == [True, True, True]
    assert rig.outbox.oldest(10) == []


def test_local_alarm_offline(rig: Rig) -> None:
    rig.broker.down = True

    poll_minutes(rig, BREAK_START, 14)
    assert rig.alarms.raised == []
    poll_minutes(rig, BREAK_START + 14 * MINUTE, 6)

    assert rig.gateway.flush() == 0
    (alarm,) = rig.alarms.raised
    assert (alarm.code, alarm.channel, alarm.since_ts) == ("W-AIR-BREAK", "AIR", BREAK_START)
    assert alarm.ts == BREAK_START + 14 * MINUTE
    assert alarm.message == "The compressor is running during the break (since 10:00): 22.0 kW."
    assert len(waiting_minutes(rig.outbox)) == 20


def test_no_alarm_outside_a_break_or_below_running_power(rig: Rig) -> None:
    poll_minutes(rig, AFTER_BREAK, 20)
    rig.air.set_kw(3.0)
    poll_minutes(rig, BREAK_START, 20)

    assert rig.alarms.raised == []


def test_meter_that_does_not_answer_is_left_out(rig: Rig) -> None:
    meters: list[Meter] = [rig.air, SilentMeter()]
    gateway = Gateway(meters, rig.outbox, rig.broker, rig.alarms)

    gateway.poll_once(AFTER_BREAK)

    (item,) = rig.outbox.oldest(10)
    assert [r.channel for r in decode_batch(item.payload).readings] == ["AIR"]


def test_poll_needs_a_whole_minute(rig: Rig) -> None:
    with pytest.raises(ValueError, match="whole minute"):
        rig.gateway.poll_once(AFTER_BREAK + 30)


def test_run_polls_each_new_minute_once(rig: Rig) -> None:
    shown = iter([AFTER_BREAK, AFTER_BREAK, AFTER_BREAK + MINUTE, AFTER_BREAK + 2 * MINUTE])
    stop = threading.Event()

    def plant_clock() -> int:
        # The plant's clock, read again and again; the run stops once the list is used up.
        try:
            return next(shown)
        except StopIteration:
            stop.set()
            return AFTER_BREAK + 2 * MINUTE

    run_gateway(rig.gateway, plant_clock, stop, idle_s=0)

    sent_minutes = [decode_batch(payload).readings[0].ts for payload in rig.broker.received]
    assert sent_minutes == [AFTER_BREAK + m * MINUTE for m in range(3)]
    assert rig.outbox.oldest(10) == []
