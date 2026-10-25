"""Modbus register encoding for meter values.

A float32 value takes two 16-bit holding registers in IEEE 754 form, high word first, which is
the usual Modbus order and the one pymodbus uses by default.
"""

import struct
from collections.abc import Sequence


def encode_float32(value: float) -> tuple[int, int]:
    high, low = struct.unpack(">HH", struct.pack(">f", value))
    return high, low


def decode_float32(registers: Sequence[int]) -> float:
    if len(registers) != 2:
        raise ValueError(f"a float32 value needs 2 registers, got {len(registers)}")
    value: float = struct.unpack(">f", struct.pack(">HH", *registers))[0]
    return value
