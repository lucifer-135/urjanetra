"""How approved actions and scripted events change the simulated plant.

This is the only place where an action code changes the plant (DECISIONS.md D02).
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace

from urjanetra.domain.config import PlantConfig
from urjanetra.domain.time import day_index
from urjanetra.sim.aux_loads import AuxBehaviour
from urjanetra.sim.heats import BASELINE_PRACTICE, FurnacePractice
from urjanetra.sim.motors import bearing_wear
from urjanetra.sim.scenario import ActiveEvent

# Parameters of an action, for example its "effective_ts" or "hold_target_min". Actions are
# keyed by code ("A1"), or by "code:target" when they act on one machine ("A10:M-SAND").
ActionParams = dict[str, float]

REPAIRED_LEAK_FRACTION = 0.10
LID_CLOSED_FRACTION = 0.15
FULL_HEAT_CHARGE_T = 0.98
CLEAN_SCRAP_MELT_FACTOR = 0.98
DEFAULT_HOLD_TARGET_MIN = 15.0
# A worn pump impeller also raises the pump motor's vibration, but far less than a bearing.
PUMP_VIBRATION_WEAR_AT_FULL_RAMP = 0.4
SECONDS_PER_DAY = 86_400


@dataclass(frozen=True)
class PlantBehaviour:
    practice: FurnacePractice
    aux: AuxBehaviour
    use_plan: bool
    motor_wear: dict[str, float] = field(default_factory=dict)
    # The share of the APFC panel's capacitor correction that works (event E6 lowers it).
    apfc_working_share: float = 1.0


def behaviour_for(
    actions: Mapping[str, ActionParams],
    events: Sequence[ActiveEvent],
    plant: PlantConfig,
    now_ts: int,
) -> PlantBehaviour:
    """Plant behaviour at `now_ts` with these actions in effect and these events started."""
    practice = BASELINE_PRACTICE
    aux = AuxBehaviour()
    if "A1" in actions:
        aux = replace(aux, leak_fraction=REPAIRED_LEAK_FRACTION)
    if "A2" in actions:
        aux = replace(aux, compressor_on_in_breaks=False, compressor_on_sunday_prob=0.0)
    if "A3" in actions:
        target = actions["A3"].get("hold_target_min", DEFAULT_HOLD_TARGET_MIN)
        practice = replace(practice, hold_mean_min=target)
    if "A4" in actions:
        practice = replace(practice, lid_open_fraction=LID_CLOSED_FRACTION)
    if "A5" in actions:
        practice = replace(
            practice, charge_mean_t=FULL_HEAT_CHARGE_T, melt_energy_factor=CLEAN_SCRAP_MELT_FACTOR
        )
    if "A7" in actions:
        aux = replace(aux, motor_idle_running=False)
    if "A8" in actions:
        aux = replace(aux, pumps_follow_furnace=True)
    if "A9" in actions:
        aux = replace(aux, daylight_lights_on=False)
    # A10 and A12 (repairs) only end events, and A11 (revert) is applied by removing the
    # reverted action before this function is called, so none of them changes the plant here.

    motor_wear: dict[str, float] = {}
    apfc_working_share = 1.0
    for event in events:
        if _ended_by_action(event, actions):
            continue
        if event.kind == "apfc_fault":
            apfc_working_share = min(apfc_working_share, 1 - event.params["lost_share"])
            continue
        aux = _apply_event(event, aux, motor_wear, plant, now_ts)
    return PlantBehaviour(
        practice=practice,
        aux=aux,
        use_plan="A6" in actions,
        motor_wear=motor_wear,
        apfc_working_share=apfc_working_share,
    )


def _ended_by_action(event: ActiveEvent, actions: Mapping[str, ActionParams]) -> bool:
    if event.ends_with is None:
        return False
    key = f"{event.ends_with}:{event.target}" if event.target else event.ends_with
    params = actions.get(key)
    return params is not None and params.get("effective_ts", -math.inf) >= event.start_ts


def _apply_event(
    event: ActiveEvent,
    aux: AuxBehaviour,
    motor_wear: dict[str, float],
    plant: PlantConfig,
    now_ts: int,
) -> AuxBehaviour:
    match event.kind:
        case "air_leak":
            return replace(aux, extra_air_leak_kw=aux.extra_air_leak_kw + event.params["extra_kw"])
        case "bearing_wear":
            motor_id = _require_target(event)
            alarm_mm_s = next(m.alarm_mm_s for m in plant.motors if m.id == motor_id)
            motor_wear[motor_id] = bearing_wear(
                day_index(now_ts),
                onset_day=day_index(event.start_ts),
                alarm_day=int(event.params["alarm_day"]),
                alarm_mm_s=alarm_mm_s,
            )
            return aux
        case "pump_wear":
            elapsed_days = (now_ts - event.start_ts) / SECONDS_PER_DAY
            ramp = min(1.0, max(0.0, elapsed_days / event.params["ramp_days"]))
            motor_wear[_require_target(event)] = PUMP_VIBRATION_WEAR_AT_FULL_RAMP * ramp
            return replace(aux, pump_wear_factor=1 + event.params["increase"] * ramp)
        case "sand_left_running":
            return replace(aux, sand_left_running=True)
        case "extra_fettling_shift":
            return replace(aux, extra_fettling_shift=True)
        case "apfc_fault":
            # Applied to the behaviour's APFC share by `behaviour_for`, not to the loads.
            return aux


def _require_target(event: ActiveEvent) -> str:
    if event.target is None:
        raise ValueError(f"event {event.code} ({event.kind}) needs a target motor")
    return event.target
