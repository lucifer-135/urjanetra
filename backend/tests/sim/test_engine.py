import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import replace

import numpy as np
import pytest

from urjanetra.domain.config import load_plant_config, load_tariff_config
from urjanetra.domain.time import day_start_ts, is_working_day
from urjanetra.sim.aux_loads import AuxBehaviour
from urjanetra.sim.effects import ActionParams, PlantBehaviour, behaviour_for
from urjanetra.sim.engine import PlantSimulator, SimWindow
from urjanetra.sim.heats import BASELINE_PRACTICE, FurnacePractice
from urjanetra.sim.quality import reject_rates
from urjanetra.sim.scenario import ActiveEvent, load_scenario

SEED = 42
METERED = {"INC", "F1", "F2", "AIR", "SAND", "FETT", "PUMP"}
ALL_FIXES: dict[str, ActionParams] = {
    code: {"effective_ts": 0.0} for code in ("A1", "A2", "A4", "A5", "A6", "A7", "A8", "A9")
}
ALL_FIXES["A3"] = {"effective_ts": 0.0, "hold_target_min": 15.0}


def simulator() -> PlantSimulator:
    return PlantSimulator(load_plant_config(), load_tariff_config(), load_scenario("demo"), SEED)


def behaviour(
    at_ts: int,
    actions: Mapping[str, ActionParams] | None = None,
    events: Sequence[ActiveEvent] = (),
) -> PlantBehaviour:
    return behaviour_for(actions or {}, events, load_plant_config(), at_ts)


def run_day(sim: PlantSimulator, day: int, plant_behaviour: PlantBehaviour) -> SimWindow:
    return sim.simulate_window(day_start_ts(day), day_start_ts(day + 1), plant_behaviour)


def series(window: SimWindow) -> dict[str, list[float]]:
    by_channel: dict[str, list[float]] = {}
    for reading in sorted(window.batch.readings, key=lambda r: (r.channel, r.ts)):
        by_channel.setdefault(reading.channel, []).append(reading.kw)
    return by_channel


def scenario_event(code: str, at_ts: int) -> ActiveEvent:
    return next(event for event in load_scenario("demo").active_events(at_ts) if event.code == code)


def test_scenario_loads() -> None:
    scenario = load_scenario("demo")

    assert scenario.landing_day == 66
    assert {event.code for event in scenario.events} == {"E1", "E2", "E3", "E4", "E6", "X1"}
    assert len(scenario.chapters) == 10
    assert all(chapter.screen.startswith("/") for chapter in scenario.chapters)


def test_no_actions_means_baseline_behaviour() -> None:
    plain = behaviour(day_start_ts(10))

    assert plain.practice == BASELINE_PRACTICE
    assert plain.aux == AuxBehaviour()
    assert plain.use_plan is False


def test_all_fixes_give_improved_behaviour() -> None:
    improved = behaviour(day_start_ts(40), ALL_FIXES)

    assert improved.practice == FurnacePractice(15.0, 0.15, 0.98, 0.98)
    assert improved.use_plan is True
    assert improved.aux == AuxBehaviour(
        leak_fraction=0.10,
        compressor_on_in_breaks=False,
        compressor_on_sunday_prob=0.0,
        motor_idle_running=False,
        pumps_follow_furnace=True,
        daylight_lights_on=False,
    )


def test_event_ends_when_its_action_takes_effect() -> None:
    leak_start = day_start_ts(38) + (14 * 60 + 20) * 60
    e1 = scenario_event("E1", leak_start)

    before_repair = behaviour(leak_start, {"A1": {"effective_ts": leak_start - 86_400}}, [e1])
    after_repair = behaviour(leak_start, {"A1": {"effective_ts": leak_start + 3_600}}, [e1])

    assert before_repair.aux.extra_air_leak_kw == pytest.approx(8.0)
    assert after_repair.aux.extra_air_leak_kw == 0.0


def test_determinism() -> None:
    digests = []
    for _ in range(2):
        window = run_day(simulator(), 10, behaviour(day_start_ts(10)))
        text = "\n".join(
            f"{r.channel},{r.ts},{r.kw:.4f}"
            for r in sorted(window.batch.readings, key=lambda r: (r.channel, r.ts))
        )
        digests.append(hashlib.sha256(text.encode()).hexdigest())

    assert digests[0] == digests[1]


def test_metered_channels_every_minute() -> None:
    window = run_day(simulator(), 10, behaviour(day_start_ts(10)))

    assert {reading.channel for reading in window.batch.readings} == METERED
    assert len(window.batch.readings) == len(METERED) * 1440


def incomer_power_factor(window: SimWindow, loaded_kw: float = 300.0) -> float:
    """The incomer's power factor over the minutes it carried more than `loaded_kw`."""
    incomer = [r for r in window.batch.readings if r.channel == "INC" and r.kw > loaded_kw]
    kw = sum(r.kw for r in incomer)
    kvar = sum(r.kvar or 0.0 for r in incomer)
    return kw / float(np.hypot(kw, kvar))


def test_every_reading_carries_reactive_power() -> None:
    window = run_day(simulator(), 10, behaviour(day_start_ts(10)))

    assert all(reading.kvar is not None and reading.kvar >= 0 for reading in window.batch.readings)


def test_the_apfc_panel_holds_the_incomer_power_factor() -> None:
    window = run_day(simulator(), 10, behaviour(day_start_ts(10)))

    assert incomer_power_factor(window) == pytest.approx(0.99, abs=0.005)


def test_an_apfc_fault_lowers_the_power_factor_but_not_the_power() -> None:
    fault_start = day_start_ts(88) + (9 * 60 + 30) * 60
    e6 = scenario_event("E6", fault_start)
    day_end = day_start_ts(89)
    healthy = simulator().simulate_window(fault_start, day_end, behaviour(fault_start))
    faulty = simulator().simulate_window(fault_start, day_end, behaviour(fault_start, events=[e6]))

    assert incomer_power_factor(faulty) < 0.93
    assert series(faulty) == series(healthy)
    labels = [label for label in faulty.labels if label.code == "E6"]
    assert [label.channel for label in labels] == ["INC"]


def test_repairing_the_apfc_panel_ends_the_fault() -> None:
    fault_start = day_start_ts(88) + (9 * 60 + 30) * 60
    e6 = scenario_event("E6", fault_start)

    before = behaviour(fault_start, {"A12:INC": {"effective_ts": fault_start - 86_400}}, [e6])
    after = behaviour(fault_start, {"A12:INC": {"effective_ts": fault_start + 3_600}}, [e6])

    assert before.apfc_working_share == 0.0
    assert after.apfc_working_share == 1.0


def test_actions_change_only_their_channels() -> None:
    start = day_start_ts(40)

    plain = series(run_day(simulator(), 40, behaviour(start)))
    repaired = series(run_day(simulator(), 40, behaviour(start, {"A1": {"effective_ts": start}})))

    assert {channel for channel in plain if plain[channel] != repaired[channel]} == {"AIR", "INC"}


def test_e1_step() -> None:
    leak_start = day_start_ts(38) + (14 * 60 + 20) * 60
    e1 = scenario_event("E1", leak_start)

    leaking = series(
        simulator().simulate_window(
            leak_start, day_start_ts(39), behaviour(leak_start, events=[e1])
        )
    )
    usual = series(simulator().simulate_window(leak_start, day_start_ts(39), behaviour(leak_start)))

    assert np.mean(leaking["AIR"]) - np.mean(usual["AIR"]) == pytest.approx(8.0, abs=0.5)


def test_e4_sunday() -> None:
    left_on = day_start_ts(49) + 6 * 3600
    e4 = scenario_event("E4", left_on)

    window = simulator().simulate_window(left_on, day_start_ts(50), behaviour(left_on, events=[e4]))
    sand = series(window)["SAND"]

    assert np.mean(sand) == pytest.approx(15.0, abs=0.5)
    assert window.batch.heats == ()
    assert all(record.liquid_t == 0 for record in window.batch.shift_production)


def test_quality_drift() -> None:
    short_hold = replace(BASELINE_PRACTICE, hold_mean_min=12.0)
    week = [day for day in range(79, 86) if is_working_day(day)]
    plant = load_plant_config()
    sg_rates = [reject_rates(day, short_hold, plant, SEED).sg for day in week]

    sim = simulator()
    drifting = behaviour(day_start_ts(79), {"A3": {"effective_ts": 0.0, "hold_target_min": 12.0}})
    records = [
        record for day in week for record in run_day(sim, day, drifting).batch.shift_production
    ]
    rejected = sum(record.rejected_t for record in records)
    castings = sum(record.rejected_t + record.good_castings_t for record in records)

    assert np.mean(sg_rates) == pytest.approx(0.08, abs=0.01)
    assert rejected / castings == pytest.approx(0.056, abs=0.006)


def test_labels_written() -> None:
    window = run_day(simulator(), 10, behaviour(day_start_ts(10)))
    losses = {label.code: label for label in window.labels if label.kind == "loss"}

    assert set(losses) == {"L1", "L2", "L3", "L4", "L5"}
    assert all(label.true_kwh > 0 for label in losses.values())


@pytest.mark.slow
def test_full_month_targets() -> None:
    sim = simulator()

    def month_sec(days: range, actions: Mapping[str, ActionParams]) -> float:
        kwh = 0.0
        tonnes = 0.0
        for day in days:
            window = run_day(sim, day, behaviour(day_start_ts(day), actions))
            kwh += sum(r.kw for r in window.batch.readings if r.channel == "INC") / 60
            tonnes += sum(heat.liquid_t for heat in window.batch.heats)
        return kwh / tonnes

    assert month_sec(range(1, 29), {}) == pytest.approx(928, abs=25)
    assert month_sec(range(29, 57), ALL_FIXES) == pytest.approx(830, abs=25)
