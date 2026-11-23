from importlib import resources
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from urjanetra.domain.config import (
    PlantConfig,
    load_plant_config,
    load_tariff_config,
    load_tariff_presets,
)

TARIFF_HEADER = """\
normal_inr_per_kwh: 7.50
peak_multiplier: 1.2
solar_multiplier: 0.8
windows:
"""


def write_tariff(tmp_path: Path, windows: str) -> Path:
    path = tmp_path / "tariff.yaml"
    path.write_text(TARIFF_HEADER + windows, encoding="utf-8")
    return path


def test_overlapping_slots_rejected(tmp_path: Path) -> None:
    path = write_tariff(
        tmp_path,
        '  - {slot: peak, start: "06:00", end: "09:00"}\n'
        '  - {slot: solar, start: "08:00", end: "17:00"}\n',
    )

    with pytest.raises(ValidationError, match="overlap"):
        load_tariff_config(path)


def test_window_must_end_after_start(tmp_path: Path) -> None:
    path = write_tariff(tmp_path, '  - {slot: solar, start: "17:00", end: "09:00"}\n')

    with pytest.raises(ValidationError, match="end after"):
        load_tariff_config(path)


def test_window_may_end_at_midnight(tmp_path: Path) -> None:
    path = write_tariff(tmp_path, '  - {slot: peak, start: "18:00", end: "00:00"}\n')

    window = load_tariff_config(path).windows[0]

    assert (window.start_minute, window.end_minute) == (1080, 1440)


def test_tariff_presets_name_their_source() -> None:
    presets = load_tariff_presets()
    odisha = presets[0]

    assert [preset.id for preset in presets] == ["odisha", "jammu_kashmir"]
    assert all(preset.name and preset.source for preset in presets)
    assert [(w.slot, w.start_minute, w.end_minute) for w in odisha.tariff.windows] == [
        ("solar", 480, 960),
        ("peak", 1080, 1440),
    ]


def test_window_on_quarter_hours(tmp_path: Path) -> None:
    path = write_tariff(tmp_path, '  - {slot: peak, start: "06:10", end: "09:00"}\n')

    with pytest.raises(ValidationError, match="15-minute"):
        load_tariff_config(path)


def test_melting_energy_needs_every_alloy() -> None:
    packaged = resources.files("urjanetra").joinpath("config", "plant.yaml")
    data = yaml.safe_load(packaged.read_text(encoding="utf-8"))
    del data["melting_energy_kwh_per_t"]["sg"]

    with pytest.raises(ValidationError, match="melting energy"):
        PlantConfig.model_validate(data)


def test_motor_must_use_a_known_channel() -> None:
    packaged = resources.files("urjanetra").joinpath("config", "plant.yaml")
    data = yaml.safe_load(packaged.read_text(encoding="utf-8"))
    data["motors"][0]["channel"] = "NOPE"

    with pytest.raises(ValidationError, match="unknown channel"):
        PlantConfig.model_validate(data)


def test_plant_config_values() -> None:
    plant = load_plant_config()

    assert plant.demand_limit_kw == 1187
    assert plant.crew_max == {"A": 5, "B": 5, "C": 3}
