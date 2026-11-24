import asyncio
import threading
import time
from collections.abc import Iterator, Sequence
from contextlib import contextmanager

import pytest

from urjanetra.domain.config import load_meter_map, load_plant_config
from urjanetra.domain.time import day_start_ts
from urjanetra.edge.modbus_meter import (
    EmulatedMeter,
    MeterReadError,
    ModbusTcpMeter,
    emulated_meters,
    serve_meters,
    tcp_meters,
)
from urjanetra.edge.registers import decode_float32

POWER_ADDRESS = 3059
REACTIVE_ADDRESS = 3067
CLOCK_ADDRESS = 1836
MINUTE_TS = day_start_ts(113) + 10 * 3600


@contextmanager
def serving(meters: Sequence[EmulatedMeter]) -> Iterator[None]:
    """Run the meters' Modbus TCP servers on a background event loop for one test."""
    loop = asyncio.new_event_loop()
    task: asyncio.Task[None] | None = None

    def run() -> None:
        nonlocal task
        asyncio.set_event_loop(loop)
        task = loop.create_task(serve_meters(meters, host="127.0.0.1"))
        try:
            loop.run_until_complete(task)
        except asyncio.CancelledError:
            pass

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    try:
        yield
    finally:
        loop.call_soon_threadsafe(lambda: task.cancel() if task is not None else None)
        thread.join(timeout=5)
        loop.close()


def read_kw(reader: ModbusTcpMeter) -> float:
    # The servers start listening a moment after the thread starts.
    deadline = time.monotonic() + 5
    while True:
        try:
            return decode_float32(reader.read_power_registers())
        except MeterReadError:
            if time.monotonic() > deadline:
                raise
            time.sleep(0.05)


def test_gateway_reads_an_emulated_meter_over_modbus_tcp(free_port: int) -> None:
    meter = EmulatedMeter(
        "AIR", free_port, POWER_ADDRESS, CLOCK_ADDRESS, reactive_address=REACTIVE_ADDRESS
    )
    meter.set_kw(31.4)
    meter.set_kvar(20.5)
    meter.set_clock(MINUTE_TS)

    with serving([meter]):
        reader = ModbusTcpMeter(
            "AIR",
            "127.0.0.1",
            free_port,
            POWER_ADDRESS,
            CLOCK_ADDRESS,
            reactive_address=REACTIVE_ADDRESS,
        )
        first = read_kw(reader)
        first_clock = reader.read_clock()
        first_kvar = decode_float32(reader.read_reactive_registers())
        meter.set_kw(12.5)
        meter.set_clock(MINUTE_TS + 60)
        second = read_kw(reader)
        second_clock = reader.read_clock()
        reader.close()

    assert first == pytest.approx(31.4, abs=1e-5)
    assert first_kvar == pytest.approx(20.5, abs=1e-5)
    assert second == pytest.approx(12.5, abs=1e-5)
    assert (first_clock, second_clock) == (MINUTE_TS, MINUTE_TS + 60)


def test_reader_reports_a_meter_that_does_not_answer(free_port: int) -> None:
    reader = ModbusTcpMeter(
        "AIR",
        "127.0.0.1",
        free_port,
        POWER_ADDRESS,
        CLOCK_ADDRESS,
        timeout_s=0.2,
        reactive_address=REACTIVE_ADDRESS,
    )

    with pytest.raises(MeterReadError, match="AIR"):
        reader.read_power_registers()
    reader.close()


def test_meter_map_covers_every_metered_channel() -> None:
    meter_map = load_meter_map()
    metered = [channel.code for channel in load_plant_config().channels if not channel.derived]

    assert [meter.channel for meter in emulated_meters(meter_map)] == metered
    assert [meter.channel for meter in tcp_meters(meter_map, "127.0.0.1")] == metered
    assert len({meter.port for meter in meter_map.meters}) == len(meter_map.meters)
