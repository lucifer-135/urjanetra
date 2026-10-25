import pytest
from pymodbus.client import ModbusTcpClient

from urjanetra.edge.registers import (
    decode_float32,
    decode_uint32,
    encode_float32,
    encode_uint32,
)


def test_float32_roundtrip() -> None:
    assert decode_float32(encode_float32(31.4)) == pytest.approx(31.4, abs=1e-5)


def test_float32_puts_the_high_word_first() -> None:
    # 1.0 is 0x3F800000 in IEEE 754.
    assert encode_float32(1.0) == (0x3F80, 0x0000)


def test_float32_matches_pymodbus() -> None:
    # Any Modbus tool reading the emulated meters must see the same value as the gateway.
    registers = ModbusTcpClient.convert_to_registers(31.4, ModbusTcpClient.DATATYPE.FLOAT32)

    assert encode_float32(31.4) == tuple(registers)


def test_decode_float32_needs_two_registers() -> None:
    with pytest.raises(ValueError, match="2 registers"):
        decode_float32([0x3F80])


def test_uint32_roundtrip_puts_the_high_word_first() -> None:
    # A Unix timestamp, as the emulated meters show the minute their values belong to.
    assert encode_uint32(1_777_257_000) == (0x69EE, 0xCA28)
    assert decode_uint32(encode_uint32(1_777_257_000)) == 1_777_257_000
