"""Plant and tariff configuration, loaded from YAML files and validated with Pydantic."""

from datetime import time
from importlib import resources
from itertools import pairwise
from pathlib import Path
from typing import Literal, Self, get_args

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

ShiftName = Literal["A", "B", "C"]
Alloy = Literal["grey", "sg"]
LoadGroup = Literal["incomer", "furnace", "air", "sand_fettling", "pumps", "lighting_misc"]
MINUTES_PER_DAY = 1440


class _Config(BaseModel):
    # Unknown keys are errors, so a typo in a YAML file cannot be silently ignored.
    model_config = ConfigDict(extra="forbid", frozen=True)


class FurnaceConfig(_Config):
    code: str
    capacity_t: float
    rated_kw: float
    holding_kw: float
    lid_extra_kw: float
    fixed_loss_kwh: float


class ProductionConfig(_Config):
    mean_t_per_day: float
    sd_t_per_day: float
    min_t: float
    max_t: float
    sg_share_mean: float
    sg_share_sd: float


class BreakConfig(_Config):
    start: time
    minutes: int


class ChannelConfig(_Config):
    code: str
    name: str
    group: LoadGroup
    derived: bool = False


class MotorConfig(_Config):
    id: str
    channel: str
    name: str
    warn_mm_s: float
    alarm_mm_s: float


class WasteRuleConfig(_Config):
    """Plant facts and action targets the waste rules use (ARCHITECTURE.md section 6.7)."""

    # Until the references are learned at the end of day 28, a load counts as running above
    # these levels.
    air_running_kw: float
    motor_running_kw: dict[str, float]
    # Nameplate power of the compressor running unloaded, with no air used and no leaks.
    compressor_unloaded_kw: float
    # Targets that the savings estimates assume, matching the recommended actions.
    achievable_leak_share: float
    hold_target_min: float
    full_charge_t: float
    clean_scrap_melt_saving: float
    pump_standby_after_min: int
    switchable_lighting_share: float
    daylight_start: time
    daylight_end: time


class PowerConfig(_Config):
    """Reactive power and kVA demand (ARCHITECTURE.md section 6.7, rules W-PF and W-KVA)."""

    # Each load group's own power factor, before any correction.
    natural_power_factor: dict[LoadGroup, float]
    # The automatic power factor correction (APFC) panel at the incomer switches capacitors in
    # and out to hold this power factor.
    apfc_target_power_factor: float = Field(gt=0, le=1)
    # W-PF fires when the incomer's power factor over the last loaded hour is below this.
    alert_power_factor: float = Field(gt=0, le=1)
    # W-KVA fires when a 15-minute block is heading above the maximum demand the plant aims to
    # keep under, because the month's highest block sets its demand charge.
    max_demand_target_kva: float = Field(gt=0)
    demand_charge_inr_per_kva_month: float = Field(ge=0)

    @model_validator(mode="after")
    def check_power_factors(self) -> Self:
        if "incomer" in self.natural_power_factor:
            raise ValueError("the incomer has no power factor of its own; it sums the loads")
        if any(not 0 < pf <= 1 for pf in self.natural_power_factor.values()):
            raise ValueError("a power factor must be above 0 and at most 1")
        return self


class PlantConfig(_Config):
    name: str
    furnaces: tuple[FurnaceConfig, ...]
    melting_energy_kwh_per_t: dict[Alloy, float]
    demand_limit_kw: float
    mould_store_t: float
    crew_max: dict[ShiftName, int]
    production: ProductionConfig
    casting_yield: float
    reject_rate_mean: float
    reject_rate_sd: float
    breaks: tuple[BreakConfig, ...]
    channels: tuple[ChannelConfig, ...]
    motors: tuple[MotorConfig, ...]
    emission_kg_per_kwh: float
    waste_rules: WasteRuleConfig
    power: PowerConfig

    @model_validator(mode="after")
    def check_melting_energy(self) -> Self:
        missing = set(get_args(Alloy)) - set(self.melting_energy_kwh_per_t)
        if missing:
            raise ValueError(f"melting energy is missing for alloys: {', '.join(sorted(missing))}")
        return self

    @model_validator(mode="after")
    def check_motor_channels(self) -> Self:
        channel_codes = {channel.code for channel in self.channels}
        unknown = [motor.id for motor in self.motors if motor.channel not in channel_codes]
        if unknown:
            raise ValueError(f"motors {', '.join(unknown)} use an unknown channel")
        return self


class TariffWindow(_Config):
    slot: Literal["peak", "solar"]
    start: time
    # 00:00 as an end means midnight at the end of the day, as in an 18:00 to 24:00 peak.
    end: time

    @property
    def start_minute(self) -> int:
        return self.start.hour * 60 + self.start.minute

    @property
    def end_minute(self) -> int:
        if self.end == time(0, 0):
            return MINUTES_PER_DAY
        return self.end.hour * 60 + self.end.minute

    @model_validator(mode="after")
    def check_window(self) -> Self:
        if self.end_minute <= self.start_minute:
            raise ValueError(f"tariff window {self.start}-{self.end} must end after it starts")
        # Demand and Time-of-Day billing use 15-minute intervals, so every interval
        # must fall inside exactly one tariff slot.
        for boundary in (self.start, self.end):
            if boundary.minute % 15 or boundary.second:
                raise ValueError(f"tariff window boundary {boundary} must be on a 15-minute mark")
        return self


class TariffConfig(_Config):
    normal_inr_per_kwh: float
    peak_multiplier: float
    solar_multiplier: float
    windows: tuple[TariffWindow, ...]

    @model_validator(mode="after")
    def check_no_overlap(self) -> Self:
        ordered = sorted(self.windows, key=lambda window: window.start)
        for earlier, later in pairwise(ordered):
            if later.start_minute < earlier.end_minute:
                raise ValueError(
                    f"tariff windows overlap: {earlier.slot} {earlier.start}-{earlier.end} "
                    f"and {later.slot} {later.start}-{later.end}"
                )
        return self


class MeterConfig(_Config):
    channel: str
    port: int = Field(ge=1, le=65535)


class MeterMapConfig(_Config):
    """Where the emulated meters listen and which registers hold their readings."""

    unit_id: int = Field(ge=1, le=247)
    # Zero-based holding register address of total active power (float32, kW, 2 registers).
    active_power_kw_address: int = Field(ge=0, le=65534)
    # Zero-based holding register address of total reactive power (float32, kVAr, 2 registers).
    reactive_power_kvar_address: int = Field(ge=0, le=65534)
    # Zero-based holding register address of the meter clock (uint32 Unix seconds, 2 registers).
    clock_address: int = Field(ge=0, le=65534)
    meters: tuple[MeterConfig, ...]

    @model_validator(mode="after")
    def check_unique_meters(self) -> Self:
        channels = [meter.channel for meter in self.meters]
        ports = [meter.port for meter in self.meters]
        if len(set(channels)) != len(channels) or len(set(ports)) != len(ports):
            raise ValueError("each meter needs its own channel and its own port")
        return self


def load_plant_config(path: Path | None = None) -> PlantConfig:
    """Load the plant configuration; by default the packaged `config/plant.yaml`."""
    return PlantConfig.model_validate(_load_yaml(path, "plant.yaml"))


def load_tariff_config(path: Path | None = None) -> TariffConfig:
    """Load the tariff configuration; by default the packaged `config/tariff.yaml`."""
    return TariffConfig.model_validate(_load_yaml(path, "tariff.yaml"))


class TariffPreset(_Config):
    id: str
    name: str
    # Where the hours come from, for anyone checking them.
    source: str
    tariff: TariffConfig


class _TariffPresets(_Config):
    presets: tuple[TariffPreset, ...]


def load_tariff_presets(path: Path | None = None) -> tuple[TariffPreset, ...]:
    """Other states' Time-of-Day hours to compare plans with; `config/tariff_presets.yaml`."""
    return _TariffPresets.model_validate(_load_yaml(path, "tariff_presets.yaml")).presets


class RetrofitSpec(_Config):
    code: str
    name: str
    # The load group whose measured energy the retrofit reduces.
    group: LoadGroup
    saving_share: float = Field(gt=0, lt=1)
    cost_inr: float = Field(gt=0)


class SolarSpec(_Config):
    kwh_per_kwp_per_day: float = Field(gt=0)
    cost_inr_per_kwp: float = Field(gt=0)


class BatterySpec(_Config):
    cost_inr_per_kwh: float = Field(gt=0)
    round_trip_efficiency: float = Field(gt=0, le=1)
    max_c_rate: float = Field(gt=0)


class UpgradeConfig(_Config):
    retrofits: tuple[RetrofitSpec, ...]
    solar: SolarSpec
    battery: BatterySpec


def load_upgrade_config(path: Path | None = None) -> UpgradeConfig:
    """Prices and savings for the upgrade options; by default `config/upgrades.yaml`."""
    return UpgradeConfig.model_validate(_load_yaml(path, "upgrades.yaml"))


def load_meter_map(path: Path | None = None) -> MeterMapConfig:
    """Load the emulated meters' register map; by default the packaged `config/meter_map.yaml`."""
    return MeterMapConfig.model_validate(_load_yaml(path, "meter_map.yaml"))


def _load_yaml(path: Path | None, packaged_name: str) -> object:
    if path is None:
        packaged = resources.files("urjanetra").joinpath("config", packaged_name)
        text = packaged.read_text(encoding="utf-8")
    else:
        text = path.read_text(encoding="utf-8")
    loaded: object = yaml.safe_load(text)
    return loaded
