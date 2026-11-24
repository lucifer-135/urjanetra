"""Simulation engine: meter readings, heats, shift production and answer-key labels for a window.

Each day's heats are fixed the first time any window of that day is simulated, using the
furnace practice in effect at that moment, so a practice change takes effect the next day.
"""

from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, replace

import numpy as np
import numpy.typing as npt

from urjanetra.domain.batch import (
    HeatRecord,
    IngestBatch,
    PowerReading,
    ShiftProductionRecord,
    TruthLabel,
)
from urjanetra.domain.config import PlantConfig, TariffConfig
from urjanetra.domain.tariff import TariffSlot, slot_of
from urjanetra.domain.time import day_index, day_start_ts, shift_of
from urjanetra.sim.aux_loads import AuxBehaviour, aux_minutes
from urjanetra.sim.effects import (
    CLEAN_SCRAP_MELT_FACTOR,
    DEFAULT_HOLD_TARGET_MIN,
    FULL_HEAT_CHARGE_T,
    LID_CLOSED_FRACTION,
    REPAIRED_LEAK_FRACTION,
    PlantBehaviour,
)
from urjanetra.sim.furnace import HeatResult, furnace_minutes, run_heat
from urjanetra.sim.heats import (
    MINUTES_PER_DAY,
    FurnacePractice,
    ScheduledHeat,
    habit_schedule,
    split_into_heats,
)
from urjanetra.sim.motors import motor_tags
from urjanetra.sim.production import plan_day
from urjanetra.sim.quality import SHORT_HOLD_LIMIT_MIN, reject_rates
from urjanetra.sim.reactive import reactive_minutes
from urjanetra.sim.rng import Stream, rng_for
from urjanetra.sim.scenario import ActiveEvent, Scenario
from urjanetra.sim.weather import ambient_c

FloatArray = npt.NDArray[np.float64]
BoolArray = npt.NDArray[np.bool_]

METERED_CHANNELS = ("INC", "F1", "F2", "AIR", "SAND", "FETT", "PUMP")
# Random error of each 1-minute reading; class 0.5 meters stay well inside ±0.5%.
METER_NOISE = 0.002
SHIFT_ENDS_MIN = (6 * 60, 14 * 60, 22 * 60)
SHIFT_SECONDS = 8 * 3600
IMPROVED_PRACTICE = FurnacePractice(
    hold_mean_min=DEFAULT_HOLD_TARGET_MIN,
    lid_open_fraction=LID_CLOSED_FRACTION,
    charge_mean_t=FULL_HEAT_CHARGE_T,
    melt_energy_factor=CLEAN_SCRAP_MELT_FACTOR,
)
# For each energy-using event: the channel it affects, and the aux behaviour without it.
EVENT_REMOVED: dict[str, tuple[str, Callable[[AuxBehaviour], AuxBehaviour]]] = {
    "air_leak": ("AIR", lambda aux: replace(aux, extra_air_leak_kw=0.0)),
    "pump_wear": ("PUMP", lambda aux: replace(aux, pump_wear_factor=1.0)),
    "sand_left_running": ("SAND", lambda aux: replace(aux, sand_left_running=False)),
    "extra_fettling_shift": ("FETT", lambda aux: replace(aux, extra_fettling_shift=False)),
}


@dataclass(frozen=True)
class SimWindow:
    batch: IngestBatch
    labels: tuple[TruthLabel, ...]


@dataclass(frozen=True)
class _DayHeats:
    practice: FurnacePractice
    results: tuple[HeatResult, ...]


class PlantSimulator:
    def __init__(
        self, plant: PlantConfig, tariff: TariffConfig, scenario: Scenario, seed: int
    ) -> None:
        self._plant = plant
        self._tariff = tariff
        self._scenario = scenario
        self._seed = seed
        self._day_heats: dict[int, _DayHeats] = {}
        self._channel_index = {channel.code: i for i, channel in enumerate(plant.channels)}

    def simulate_window(
        self,
        start_ts: int,
        end_ts: int,
        behaviour: PlantBehaviour,
        plan: Sequence[ScheduledHeat] | None = None,
    ) -> SimWindow:
        """Simulate [start_ts, end_ts) with one behaviour; the window may span several days."""
        if end_ts <= start_ts:
            raise ValueError(f"window end {end_ts} must be after its start {start_ts}")
        parts = []
        day = day_index(start_ts)
        while day_start_ts(day) < end_ts:
            part_start = max(start_ts, day_start_ts(day))
            part_end = min(end_ts, day_start_ts(day + 1))
            parts.append(self._simulate_part(day, part_start, part_end, behaviour, plan))
            day += 1
        return SimWindow(
            batch=IngestBatch(
                readings=tuple(r for part in parts for r in part.batch.readings),
                motor_readings=tuple(r for part in parts for r in part.batch.motor_readings),
                heats=tuple(h for part in parts for h in part.batch.heats),
                shift_production=tuple(s for part in parts for s in part.batch.shift_production),
            ),
            labels=tuple(label for part in parts for label in part.labels),
        )

    def _simulate_part(
        self,
        day: int,
        start: int,
        end: int,
        behaviour: PlantBehaviour,
        plan: Sequence[ScheduledHeat] | None,
    ) -> SimWindow:
        day_start = day_start_ts(day)
        first, last = (start - day_start) // 60, (end - day_start) // 60
        results = self._heats_around(day, behaviour, plan)
        furnace = furnace_minutes(list(results), day, self._plant)
        furnace_on = _total(furnace) > 0
        aux = aux_minutes(day, furnace_on, behaviour.aux, self._plant, self._seed)
        true_kw = {**furnace, **aux}
        true_kw["INC"] = np.sum([true_kw[code] for code in list(furnace) + list(aux)], axis=0)
        true_kvar = reactive_minutes(true_kw, behaviour.apfc_working_share, self._plant)
        ambient = ambient_c(day, self._seed)

        tags = motor_tags(day, aux, behaviour.motor_wear, ambient, self._plant, self._seed)
        labels = self._event_labels(day, start, end, behaviour, furnace_on, aux)
        if end == day_start_ts(day + 1):
            labels += self._loss_labels(day, behaviour, furnace, furnace_on, aux)
        return SimWindow(
            batch=IngestBatch(
                readings=self._readings(day, true_kw, true_kvar, first, last),
                motor_readings=tuple(tag for tag in tags if start <= tag.ts < end),
                heats=tuple(_heat_record(heat) for heat in results if start <= heat.tap_ts < end),
                shift_production=tuple(
                    self._shift_record(day_start + minute * 60, behaviour)
                    for minute in SHIFT_ENDS_MIN
                    if start < day_start + minute * 60 <= end
                ),
            ),
            labels=labels,
        )

    def _heats_for(
        self, day: int, behaviour: PlantBehaviour, plan: Sequence[ScheduledHeat] | None = None
    ) -> _DayHeats:
        if day not in self._day_heats:
            rng = rng_for(self._seed, day, Stream.HEAT_PRACTICE)
            scrap_rng = rng_for(self._seed, day, Stream.SCRAP)
            specs = split_into_heats(
                plan_day(day, self._plant, self._seed), behaviour.practice, self._plant, rng
            )
            if behaviour.use_plan and plan and day_index(plan[0].start_ts) == day:
                schedule = list(plan)
            else:
                schedule = habit_schedule(specs, day, self._plant)
            results = tuple(
                run_heat(h, behaviour.practice, self._plant, rng, scrap_rng) for h in schedule
            )
            self._day_heats[day] = _DayHeats(practice=behaviour.practice, results=results)
        return self._day_heats[day]

    def _heats_around(
        self, day: int, behaviour: PlantBehaviour, plan: Sequence[ScheduledHeat] | None
    ) -> tuple[HeatResult, ...]:
        # Yesterday's heats are included because a late heat can run past midnight.
        yesterday = self._heats_for(day - 1, behaviour).results if day > 1 else ()
        return yesterday + self._heats_for(day, behaviour, plan).results

    def _readings(
        self,
        day: int,
        true_kw: dict[str, FloatArray],
        true_kvar: dict[str, FloatArray],
        first: int,
        last: int,
    ) -> tuple[PowerReading, ...]:
        day_start = day_start_ts(day)
        readings: list[PowerReading] = []
        for channel in METERED_CHANNELS:
            index = self._channel_index[channel]
            noise = rng_for(self._seed, day, Stream.METER_NOISE_BASE + index).normal(
                1.0, METER_NOISE, MINUTES_PER_DAY
            )
            kvar_noise = rng_for(self._seed, day, Stream.REACTIVE_NOISE_BASE + index).normal(
                1.0, METER_NOISE, MINUTES_PER_DAY
            )
            measured = true_kw[channel] * noise
            measured_kvar = true_kvar[channel] * kvar_noise
            readings.extend(
                PowerReading(
                    channel=channel,
                    ts=day_start + m * 60,
                    kw=round(float(measured[m]), 3),
                    kvar=round(float(measured_kvar[m]), 3),
                )
                for m in range(first, last)
            )
        return tuple(readings)

    def _shift_record(self, shift_end: int, behaviour: PlantBehaviour) -> ShiftProductionRecord:
        shift_start = shift_end - SHIFT_SECONDS
        key = shift_of(shift_start)
        liquid_t = sg_t = good_t = rejected_t = 0.0
        ambient_values = []
        for day in sorted({day_index(shift_start), day_index(shift_end - 1)}):
            day_heats = self._heats_for(day, behaviour)
            rates = reject_rates(day, day_heats.practice, self._plant, self._seed)
            for heat in day_heats.results:
                if not shift_start <= heat.tap_ts < shift_end:
                    continue
                castings_t = heat.charge_t * self._plant.casting_yield
                rate = rates.sg if heat.alloy == "sg" else rates.grey
                liquid_t += heat.charge_t
                sg_t += heat.charge_t if heat.alloy == "sg" else 0.0
                rejected_t += castings_t * rate
                good_t += castings_t * (1 - rate)
            day_start = day_start_ts(day)
            first = max(0, (shift_start - day_start) // 60)
            last = min(MINUTES_PER_DAY, (shift_end - day_start) // 60)
            ambient_values.append(ambient_c(day, self._seed)[first:last])
        return ShiftProductionRecord(
            date=key.date,
            shift=key.shift,
            # The simulated plant always runs its plan, so planned and actual tonnes are equal.
            planned_t=liquid_t,
            liquid_t=liquid_t,
            good_castings_t=good_t,
            rejected_t=rejected_t,
            sg_share=sg_t / liquid_t if liquid_t else 0.0,
            ambient_c=float(np.concatenate(ambient_values).mean()),
        )

    def _event_labels(
        self,
        day: int,
        start: int,
        end: int,
        behaviour: PlantBehaviour,
        furnace_on: BoolArray,
        aux: dict[str, FloatArray],
    ) -> tuple[TruthLabel, ...]:
        day_start = day_start_ts(day)
        first, last = (start - day_start) // 60, (end - day_start) // 60
        labels = []
        for event in self._scenario.active_events(start):
            label = self._event_label(
                event, day, start, end, behaviour, furnace_on, aux, first, last
            )
            if label is not None:
                labels.append(label)
        practice = self._heats_for(day, behaviour).practice
        if practice.hold_mean_min < SHORT_HOLD_LIMIT_MIN:
            rates = reject_rates(day, practice, self._plant, self._seed)
            labels.append(
                TruthLabel("event", "E5", None, start, end, 0.0, {"sg_reject_rate": rates.sg})
            )
        return tuple(labels)

    def _event_label(
        self,
        event: ActiveEvent,
        day: int,
        start: int,
        end: int,
        behaviour: PlantBehaviour,
        furnace_on: BoolArray,
        aux: dict[str, FloatArray],
        first: int,
        last: int,
    ) -> TruthLabel | None:
        if event.kind == "apfc_fault":
            if behaviour.apfc_working_share >= 1.0:
                return None  # the repair (A12) has already ended this event
            return TruthLabel(
                "event",
                event.code,
                "INC",
                event.start_ts,
                end,
                0.0,
                {"apfc_working_share": behaviour.apfc_working_share},
            )
        if event.kind == "bearing_wear":
            if event.target not in behaviour.motor_wear:
                return None
            channel = next(m.channel for m in self._plant.motors if m.id == event.target)
            wear = behaviour.motor_wear[event.target]
            return TruthLabel(
                "event", event.code, channel, event.start_ts, end, 0.0, {"wear": wear}
            )

        channel, remove_event = EVENT_REMOVED[event.kind]
        without = remove_event(behaviour.aux)
        if without == behaviour.aux:
            return None  # an action has already ended this event
        usual = aux_minutes(day, furnace_on, without, self._plant, self._seed)[channel]
        extra_kwh = float((aux[channel][first:last] - usual[first:last]).sum()) / 60
        return TruthLabel("event", event.code, channel, event.start_ts, end, max(0.0, extra_kwh))

    def _loss_labels(
        self,
        day: int,
        behaviour: PlantBehaviour,
        furnace: dict[str, FloatArray],
        furnace_on: BoolArray,
        aux: dict[str, FloatArray],
    ) -> tuple[TruthLabel, ...]:
        """True daily waste of each everyday loss L1-L5, using the behaviour at day end."""
        start, end = day_start_ts(day), day_start_ts(day + 1)

        def aux_with(changed: AuxBehaviour) -> dict[str, FloatArray]:
            return aux_minutes(day, furnace_on, changed, self._plant, self._seed)

        current = behaviour.aux
        repaired_air = aux_with(
            replace(
                current,
                leak_fraction=min(current.leak_fraction, REPAIRED_LEAK_FRACTION),
                compressor_on_in_breaks=False,
                compressor_on_sunday_prob=0.0,
            )
        )
        no_idle = aux_with(replace(current, motor_idle_running=False))
        pumps_follow = aux_with(replace(current, pumps_follow_furnace=True))
        daylight_off = aux_with(replace(current, daylight_lights_on=False))

        furnace_total = _total(furnace)
        peak = np.array(
            [
                slot_of(start + m * 60, self._tariff) is TariffSlot.PEAK
                for m in range(MINUTES_PER_DAY)
            ]
        )
        furnace_kwh = _kwh(furnace_total)
        peak_kwh = _kwh(furnace_total[peak])

        waste = {
            "L1": ("AIR", _kwh(aux["AIR"]) - _kwh(repaired_air["AIR"]), {}),
            "L2": (None, self._furnace_practice_waste(day, behaviour), {}),
            "L3": (None, peak_kwh, {"peak_share": peak_kwh / furnace_kwh if furnace_kwh else 0.0}),
            "L4": (
                None,
                _kwh(aux["SAND"] + aux["FETT"])
                - _kwh(no_idle["SAND"] + no_idle["FETT"])
                + _kwh(aux["PUMP"])
                - _kwh(pumps_follow["PUMP"]),
                {},
            ),
            "L5": ("MISC", _kwh(aux["MISC"]) - _kwh(daylight_off["MISC"]), {}),
        }
        return tuple(
            TruthLabel("loss", code, channel, start, end, max(0.0, kwh), detail)
            for code, (channel, kwh, detail) in waste.items()
        )

    def _furnace_practice_waste(self, day: int, behaviour: PlantBehaviour) -> float:
        """Furnace energy today minus the energy of the same day's metal with A3-A5 applied."""
        actual = sum(heat.kwh for heat in self._heats_for(day, behaviour).results)
        rng = rng_for(self._seed, day, Stream.HEAT_PRACTICE)
        scrap_rng = rng_for(self._seed, day, Stream.SCRAP)
        specs = split_into_heats(
            plan_day(day, self._plant, self._seed), IMPROVED_PRACTICE, self._plant, rng
        )
        improved = sum(
            run_heat(heat, IMPROVED_PRACTICE, self._plant, rng, scrap_rng).kwh
            for heat in habit_schedule(specs, day, self._plant)
        )
        return actual - improved


def _heat_record(result: HeatResult) -> HeatRecord:
    return HeatRecord(**asdict(result), liquid_t=result.charge_t)


def _total(power_by_channel: dict[str, FloatArray]) -> FloatArray:
    return np.asarray(np.sum(list(power_by_channel.values()), axis=0), dtype=np.float64)


def _kwh(power_kw: FloatArray) -> float:
    return float(power_kw.sum()) / 60
