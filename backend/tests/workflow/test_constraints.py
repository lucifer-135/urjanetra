from urjanetra.domain.config import load_plant_config
from urjanetra.domain.time import day_start_ts
from urjanetra.workflow.catalogue import load_catalogue
from urjanetra.workflow.constraints import ConstraintContext, check_action

NOW = day_start_ts(40) + 11 * 3600
SLOTS_PER_DAY = 96


def context(
    furnace_last_on_ts: dict[str, int], plan: list[float] | None = None
) -> ConstraintContext:
    return ConstraintContext(
        plant=load_plant_config(),
        now_ts=NOW,
        furnace_last_on_ts=furnace_last_on_ts,
        plan_kw_by_slot=plan,
    )


def test_safety_interlock() -> None:
    pumps = load_catalogue()["A8"]

    report = check_action(pumps, {"pumps_running_min": 0}, context({"F1": NOW - 30 * 60}))

    assert not report.passed
    failed = [result for result in report.results if not result.passed]
    assert [result.name for result in failed] == ["safety_interlocks"]
    assert "cooling" in failed[0].message


def test_one_pump_kept_running_passes() -> None:
    pumps = load_catalogue()["A8"]

    report = check_action(pumps, {"pumps_running_min": 1}, context({"F1": NOW - 30 * 60}))

    assert report.passed


def test_demand_limit_check() -> None:
    plan = [600.0] * SLOTS_PER_DAY
    plan[11 * 4 + 1] = 1240.0  # the 11:15 slot

    report = check_action(load_catalogue()["A6"], {}, context({}, plan))

    assert not report.passed
    failed = [result for result in report.results if not result.passed]
    assert [result.name for result in failed] == ["demand_limit_and_capacity"]
    assert "11:15" in failed[0].message


def test_tap_temperature_check() -> None:
    report = check_action(load_catalogue()["A3"], {"tap_temp_change_c": -15.0}, context({}))

    assert not report.passed
    assert "tapping temperature" in report.results[0].message
