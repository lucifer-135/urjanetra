"""Request and response models. The frontend's TypeScript types are generated from these."""

import datetime as dt
from typing import Literal

from pydantic import BaseModel, Field


class ErrorResponse(BaseModel):
    message: str


class HealthResponse(BaseModel):
    status: Literal["ok"]


class Chapter(BaseModel):
    day: int
    title: str


class SimStatus(BaseModel):
    mode: Literal["story", "live"]
    now_ts: int
    day: int
    week: int
    phase: Literal["learning", "improving"]
    date: dt.date
    total_days: int
    landing_day: int
    chapters: list[Chapter]


class SeekRequest(BaseModel):
    day: int
    # Plant time within the day; without it the clock moves to the end of that day.
    time: dt.time | None = None


class StepRequest(BaseModel):
    minutes: int = Field(gt=0, le=24 * 60)


class ModeRequest(BaseModel):
    mode: Literal["story", "live"]


class ChannelInfo(BaseModel):
    code: str
    name: str
    group: str
    derived: bool


class MotorInfo(BaseModel):
    id: str
    channel: str
    name: str
    warn_mm_s: float
    alarm_mm_s: float


class TariffSegmentInfo(BaseModel):
    slot: Literal["peak", "solar", "normal"]
    start_minute: int
    end_minute: int
    price_inr_per_kwh: float


class ShiftInfo(BaseModel):
    name: Literal["A", "B", "C"]
    start: str
    end: str


class BreakInfo(BaseModel):
    start: str
    minutes: int


class PlantInfo(BaseModel):
    name: str
    timezone: str
    demand_limit_kw: float
    channels: list[ChannelInfo]
    motors: list[MotorInfo]
    tariff_segments: list[TariffSegmentInfo]
    shifts: list[ShiftInfo]
    breaks: list[BreakInfo]


class EnergySeries(BaseModel):
    channel: str
    ts: list[int]
    kw: list[float]


class EnergySeriesResponse(BaseModel):
    resolution: Literal["1m", "15m", "1h"]
    from_ts: int
    to_ts: int
    series: list[EnergySeries]


class HeatInfo(BaseModel):
    id: str
    furnace: str
    alloy: Literal["grey", "sg"]
    charge_t: float
    liquid_t: float
    start_ts: int
    tap_ts: int
    melt_min: int
    hold_min: int
    lid_open_min: int
    kwh: float
    kwh_per_t: float
    tap_temp_c: float
