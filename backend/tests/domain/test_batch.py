from datetime import date

import pytest
from pydantic import ValidationError

from urjanetra.domain.batch import (
    HeatRecord,
    IngestBatch,
    MotorReading,
    PowerReading,
    ShiftProductionRecord,
    decode_batch,
    encode_batch,
)

BATCH = IngestBatch(
    readings=(PowerReading("AIR", 1_767_571_200, 22.5),),
    motor_readings=(MotorReading("M-AIR", 1_767_571_200, 1.6, 41.0),),
    heats=(
        HeatRecord(
            heat_id="D001-H01",
            furnace="F1",
            alloy="sg",
            charge_t=1.0,
            liquid_t=0.97,
            start_ts=1_767_571_200,
            melt_min=55,
            hold_min=15,
            lid_open_min=6,
            tap_ts=1_767_575_760,
            kwh=640.0,
            tap_temp_c=1480.0,
            scrap_grade="mixed",
        ),
    ),
    shift_production=(
        ShiftProductionRecord(
            date=date(2026, 1, 5),
            shift="A",
            planned_t=8.0,
            liquid_t=7.8,
            good_castings_t=4.5,
            rejected_t=0.2,
            sg_share=0.4,
            ambient_c=21.0,
        ),
    ),
)


def test_batch_json_roundtrip() -> None:
    assert decode_batch(encode_batch(BATCH)) == BATCH


def test_decode_batch_rejects_an_unknown_alloy() -> None:
    payload = encode_batch(BATCH).replace(b'"sg"', b'"steel"')

    with pytest.raises(ValidationError):
        decode_batch(payload)
