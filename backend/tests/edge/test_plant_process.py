import pytest

from urjanetra.domain.config import load_meter_map, load_plant_config, load_tariff_config
from urjanetra.domain.time import day_start_ts
from urjanetra.edge.modbus_meter import emulated_meters
from urjanetra.edge.plant_process import PlantFeed
from urjanetra.edge.registers import decode_float32
from urjanetra.sim.effects import behaviour_for
from urjanetra.sim.engine import PlantSimulator
from urjanetra.sim.scenario import load_scenario

HOUR = day_start_ts(113) + 10 * 3600
SEED = 42


def simulator() -> PlantSimulator:
    return PlantSimulator(load_plant_config(), load_tariff_config(), load_scenario("demo"), SEED)


def test_plant_feed_shows_each_minute_with_its_clock() -> None:
    plant = load_plant_config()
    meters = emulated_meters(load_meter_map())
    feed = PlantFeed(meters, simulator(), plant)
    expected = simulator().simulate_window(HOUR, HOUR + 3600, behaviour_for({}, [], plant, HOUR))
    kw = {(r.channel, r.ts): r.kw for r in expected.batch.readings}

    for ts in (HOUR + 5 * 60, HOUR + 6 * 60):
        feed.write_minute(ts)

        for meter in meters:
            assert meter.read_clock() == ts
            assert decode_float32(meter.read_power_registers()) == pytest.approx(
                kw[meter.channel, ts], abs=1e-3
            )
