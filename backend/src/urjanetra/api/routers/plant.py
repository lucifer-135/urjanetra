"""The plant: channels, motors, tariff segments, shifts and breaks."""

from typing import get_args

from fastapi import APIRouter

from urjanetra.api.schemas import (
    BreakInfo,
    ChannelInfo,
    MotorInfo,
    PlantInfo,
    ShiftInfo,
    TariffSegmentInfo,
)
from urjanetra.domain.config import ShiftName, load_plant_config, load_tariff_config
from urjanetra.domain.tariff import day_segments, price_inr_per_kwh
from urjanetra.domain.time import PLANT_TZ, SIM_DAY_1, ShiftKey, shift_bounds, to_plant_time

router = APIRouter(prefix="/api/plant", tags=["plant"])


@router.get("", response_model=PlantInfo)
def get_plant() -> PlantInfo:
    plant, tariff = load_plant_config(), load_tariff_config()
    return PlantInfo(
        name=plant.name,
        timezone=str(PLANT_TZ),
        demand_limit_kw=plant.demand_limit_kw,
        channels=[
            ChannelInfo(code=c.code, name=c.name, group=c.group, derived=c.derived)
            for c in plant.channels
        ],
        motors=[
            MotorInfo(
                id=m.id,
                channel=m.channel,
                name=m.name,
                warn_mm_s=m.warn_mm_s,
                alarm_mm_s=m.alarm_mm_s,
            )
            for m in plant.motors
        ],
        tariff_segments=[
            TariffSegmentInfo(
                slot=segment.slot.value,
                start_minute=segment.start_minute,
                end_minute=segment.end_minute,
                price_inr_per_kwh=price_inr_per_kwh(segment.slot, tariff),
            )
            for segment in day_segments(tariff)
        ],
        shifts=[_shift_info(name) for name in get_args(ShiftName)],
        breaks=[
            BreakInfo(start=brk.start.strftime("%H:%M"), minutes=brk.minutes)
            for brk in plant.breaks
        ],
    )


def _shift_info(name: ShiftName) -> ShiftInfo:
    start, end = shift_bounds(ShiftKey(SIM_DAY_1, name))
    return ShiftInfo(
        name=name,
        start=to_plant_time(start).strftime("%H:%M"),
        end=to_plant_time(end).strftime("%H:%M"),
    )
