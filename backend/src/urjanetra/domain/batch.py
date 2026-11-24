"""Data handed from the plant (simulated or real) to the ingestion service, and the answer key."""

from dataclasses import dataclass, field
from datetime import date
from typing import Literal

from pydantic import TypeAdapter

from urjanetra.domain.config import Alloy, ShiftName
from urjanetra.domain.melting import ScrapGrade


@dataclass(frozen=True)
class PowerReading:
    channel: str
    ts: int
    kw: float
    # Reactive power; None from a meter or a stored batch that does not report it.
    kvar: float | None = None


@dataclass(frozen=True)
class MotorReading:
    motor_id: str
    ts: int
    vib_mm_s: float
    temp_c: float


@dataclass(frozen=True)
class HeatRecord:
    heat_id: str
    furnace: str
    alloy: Alloy
    charge_t: float
    liquid_t: float
    start_ts: int
    melt_min: int
    hold_min: int
    lid_open_min: int
    tap_ts: int
    kwh: float
    tap_temp_c: float
    scrap_grade: ScrapGrade


@dataclass(frozen=True)
class ShiftProductionRecord:
    date: date
    shift: ShiftName
    planned_t: float
    liquid_t: float
    good_castings_t: float
    rejected_t: float
    sg_share: float
    # Shift average from the gateway's temperature sensor.
    ambient_c: float


@dataclass(frozen=True)
class IngestBatch:
    readings: tuple[PowerReading, ...] = ()
    motor_readings: tuple[MotorReading, ...] = ()
    heats: tuple[HeatRecord, ...] = ()
    shift_production: tuple[ShiftProductionRecord, ...] = ()


# The JSON form of a batch: the edge gateway keeps it in its outbox and publishes it over MQTT,
# and the backend's subscriber reads it back.
_BATCH_JSON: TypeAdapter[IngestBatch] = TypeAdapter(IngestBatch)


def encode_batch(batch: IngestBatch) -> bytes:
    return _BATCH_JSON.dump_json(batch)


def decode_batch(payload: bytes) -> IngestBatch:
    """Parse and validate a batch's JSON form; raises `pydantic.ValidationError` if it is invalid."""
    return _BATCH_JSON.validate_json(payload)


@dataclass(frozen=True)
class TruthLabel:
    """Answer-key entry written only by the simulator and read only by the evaluation."""

    kind: Literal["loss", "event", "action_effect"]
    code: str
    channel: str | None
    start_ts: int
    end_ts: int
    true_kwh: float
    detail: dict[str, float] = field(default_factory=dict)
