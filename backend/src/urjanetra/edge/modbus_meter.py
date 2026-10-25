"""Emulated Modbus TCP power meters, and the gateway's reader for a meter (ARCHITECTURE.md 6.2).

Each emulated meter serves its total active power on its own TCP port, at the address in
`config/meter_map.yaml`. The plant process writes a new value every simulated minute.
"""

import asyncio
from collections.abc import Sequence

from pymodbus.client import ModbusTcpClient
from pymodbus.constants import ExcCodes
from pymodbus.exceptions import ModbusException
from pymodbus.server import ModbusTcpServer
from pymodbus.simulator import DataType, SimData, SimDevice

from urjanetra.domain.config import MeterMapConfig
from urjanetra.edge.registers import encode_float32


class MeterReadError(Exception):
    """A meter did not answer, or answered with a Modbus error."""


class EmulatedMeter:
    def __init__(self, channel: str, port: int, power_address: int, unit_id: int = 1) -> None:
        self.channel = channel
        self.port = port
        self._power_address = power_address
        self._unit_id = unit_id
        self._power = list(encode_float32(0.0))

    def set_kw(self, kw: float) -> None:
        self._power = list(encode_float32(kw))

    def read_power_registers(self) -> list[int]:
        """The registers a Modbus client would read, for a gateway in the same process."""
        return list(self._power)

    def device(self) -> SimDevice:
        """The meter as a pymodbus device: one read-only float32, refreshed on every request."""
        return SimDevice(
            id=self._unit_id,
            simdata=[
                SimData(
                    address=self._power_address,
                    values=0.0,
                    datatype=DataType.FLOAT32,
                    readonly=True,
                )
            ],
            action=self._serve_power,
        )

    async def _serve_power(
        self,
        function_code: int,
        start_address: int,
        address: int,
        count: int,
        current_registers: list[int],
        set_values: list[int] | list[bool] | None,
    ) -> ExcCodes | None:
        # pymodbus keeps its own copy of the registers; each request is given the latest value.
        offset = self._power_address - start_address
        current_registers[offset : offset + 2] = self._power
        return None


def emulated_meters(meter_map: MeterMapConfig) -> list[EmulatedMeter]:
    return [
        EmulatedMeter(
            meter.channel, meter.port, meter_map.active_power_kw_address, meter_map.unit_id
        )
        for meter in meter_map.meters
    ]


async def serve_meters(meters: Sequence[EmulatedMeter], host: str) -> None:
    """Serve every meter on its own Modbus TCP port until the task is cancelled."""
    servers = [ModbusTcpServer(meter.device(), address=(host, meter.port)) for meter in meters]
    try:
        await asyncio.gather(*(server.serve_forever() for server in servers))
    finally:
        for server in servers:
            await server.shutdown()


class ModbusTcpMeter:
    """Reads one meter's total active power over Modbus TCP, as the gateway does in the plant."""

    def __init__(
        self,
        channel: str,
        host: str,
        port: int,
        power_address: int,
        unit_id: int = 1,
        timeout_s: float = 2.0,
    ) -> None:
        self.channel = channel
        self._power_address = power_address
        self._unit_id = unit_id
        # No retries within a poll: a meter that misses a minute is left out of that minute.
        self._client = ModbusTcpClient(host, port=port, timeout=timeout_s, retries=0)

    def read_power_registers(self) -> list[int]:
        try:
            response = self._client.read_holding_registers(
                self._power_address, count=2, device_id=self._unit_id
            )
        except ModbusException as error:
            raise MeterReadError(f"The {self.channel} meter did not answer: {error}") from error
        if response.isError():
            raise MeterReadError(f"The {self.channel} meter answered with an error: {response}")
        return list(response.registers)

    def close(self) -> None:
        self._client.close()


def tcp_meters(meter_map: MeterMapConfig, host: str) -> list[ModbusTcpMeter]:
    return [
        ModbusTcpMeter(
            meter.channel, host, meter.port, meter_map.active_power_kw_address, meter_map.unit_id
        )
        for meter in meter_map.meters
    ]
