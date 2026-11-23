from urjanetra.domain.time import day_start_ts
from urjanetra.sim.scenario import load_scenario

HOUR = 3600


def test_a_demand_response_request_is_known_from_its_notice() -> None:
    scenario = load_scenario("demo")

    before = scenario.demand_request(100, day_start_ts(99) + 10 * HOUR)
    after = scenario.demand_request(100, day_start_ts(99) + 12 * HOUR)

    assert before is None
    assert after is not None
    assert after.limit_kw == 400.0
    # 14:00 to 16:00 in 15-minute slots.
    assert after.slots == range(56, 64)


def test_no_demand_response_request_on_other_days() -> None:
    scenario = load_scenario("demo")

    assert scenario.demand_request(101, day_start_ts(100) + 18 * HOUR) is None
