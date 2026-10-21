from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sqlalchemy import Connection, func, select

from urjanetra.analytics.baseline import (
    BASELINE_FEATURES,
    fit_baselines,
    fit_stats,
    load_models,
    predict,
    store_models,
)
from urjanetra.analytics.kpis import shift_kpis
from urjanetra.domain.config import load_plant_config
from urjanetra.domain.time import LEARNING_DAYS, SIM_DAY_1, day_start_ts
from urjanetra.runtime.pipeline import make_context
from urjanetra.runtime.story import branch_at, seed_story
from urjanetra.store.db import make_engine
from urjanetra.store.tables import baseline_model

# Known linear models (intercept, coefficients) that the synthetic shifts follow exactly.
TRUE_MODELS = {
    "furnace": (10.0, {"melt_t": 700.0, "sg_share": 80.0}),
    "air": (20.0, {"working": 150.0, "moulding_t": 5.0, "ambient_c": 1.0}),
    "sand_fettling": (5.0, {"working": 300.0, "moulding_t": 8.0}),
    "lighting_misc": (40.0, {"working": 18.0, "moulding_t": 0.2, "ambient_c": 0.1}),
    "pumps": (100.0, {"working": 5.0, "ambient_c": 0.3}),
}


def day_date(day: int) -> date:
    return SIM_DAY_1 + timedelta(days=day - 1)


def synthetic_shifts(days: int) -> pd.DataFrame:
    rng = np.random.default_rng(7)
    n = days * 3
    frame = pd.DataFrame(
        {
            "date": [day_date(day) for day in range(1, days + 1) for _ in range(3)],
            "shift": ["A", "B", "C"] * days,
            "melt_t": rng.uniform(0.0, 4.0, n),
            "sg_share": rng.uniform(0.0, 0.5, n),
            "working": rng.choice([0.0, 1.0], n),
            "moulding_t": rng.uniform(0.0, 4.0, n),
            "ambient_c": rng.uniform(20.0, 40.0, n),
        }
    )
    for group, (intercept, coefs) in TRUE_MODELS.items():
        frame[f"kwh_{group}"] = intercept + sum(coef * frame[name] for name, coef in coefs.items())
    frame["kwh_total"] = sum(frame[f"kwh_{group}"] for group in TRUE_MODELS)
    return frame


def test_fit_stats_known() -> None:
    stats = fit_stats(np.array([10.0, 12.0, 14.0]), np.array([11.0, 12.0, 13.0]), n_params=1)

    assert stats.cv_rmse == pytest.approx(1 / 12)
    assert stats.nmbe == 0.0
    assert stats.r2 == pytest.approx(0.75)
    assert stats.n == 3


def test_fit_stats_needs_degrees_of_freedom() -> None:
    with pytest.raises(ValueError, match="more values than parameters"):
        fit_stats(np.array([10.0, 12.0]), np.array([11.0, 12.0]), n_params=2)


def test_fit_recovers_known_models() -> None:
    models = fit_baselines(synthetic_shifts(10))

    assert set(models) == set(BASELINE_FEATURES)
    for group, (intercept, coefs) in TRUE_MODELS.items():
        model = models[group]
        assert model.features == list(coefs)
        assert model.intercept == pytest.approx(intercept)
        assert model.coefs == pytest.approx(coefs)
        assert model.stats.r2 == pytest.approx(1.0)
        assert (model.stats.n, model.day_stats.n) == (30, 10)
        assert (model.trained_from, model.trained_to) == (1, 10)


def test_predict_and_epi() -> None:
    frame = synthetic_shifts(6)
    models = fit_baselines(frame)
    kwh_total = frame["kwh_total"].to_numpy(copy=True)
    kwh_total[0] *= 1.1  # the first shift used 10% more than its model expects
    frame["kwh_total"] = kwh_total

    expected = predict(models, frame)

    assert list(expected.columns) == [
        "date",
        "shift",
        *(f"expected_{group}" for group in BASELINE_FEATURES),
        "expected_total",
        "epi",
    ]
    true_total = frame[[f"kwh_{group}" for group in TRUE_MODELS]].sum(axis=1)
    assert expected["expected_total"].tolist() == pytest.approx(true_total.tolist())
    assert expected["epi"].tolist() == pytest.approx([1.1] + [1.0] * 17)


def test_store_and_load_round_trip(conn: Connection) -> None:
    models = fit_baselines(synthetic_shifts(10))

    store_models(conn, fit_baselines(synthetic_shifts(5)))
    store_models(conn, models)

    assert load_models(conn) == models
    assert conn.execute(select(func.count()).select_from(baseline_model)).scalar_one() == 5


def test_branch_before_freeze_forgets_models(conn: Connection) -> None:
    ctx = make_context(conn, 42, "demo")
    store_models(conn, fit_baselines(synthetic_shifts(LEARNING_DAYS)))

    branch_at(ctx, day_start_ts(LEARNING_DAYS + 1))
    kept = load_models(conn)
    branch_at(ctx, day_start_ts(LEARNING_DAYS) + 12 * 3600)

    # The models are fitted when day 28 ends, so a branch on day 28 comes before them.
    assert set(kept) == set(BASELINE_FEATURES)
    assert load_models(conn) == {}


@pytest.fixture(scope="module")
def learning_shifts(learning_story: Path) -> pd.DataFrame:
    engine = make_engine(learning_story)
    with engine.connect() as connection:
        frame = shift_kpis(connection, load_plant_config(), 1, LEARNING_DAYS)
    engine.dispose()
    return frame


@pytest.mark.slow
def test_r1_holdout(learning_shifts: pd.DataFrame) -> None:
    training_end = day_date(21)
    training = learning_shifts[learning_shifts["date"] <= training_end]
    held_out = learning_shifts[learning_shifts["date"] > training_end]

    expected = predict(fit_baselines(training), held_out)

    daily = (
        held_out.assign(expected_total=expected["expected_total"])
        .groupby("date")[["kwh_total", "expected_total"]]
        .sum()
    )
    # The held-out days were not used for fitting, so no degrees of freedom are deducted.
    stats = fit_stats(daily["kwh_total"].to_numpy(), daily["expected_total"].to_numpy(), n_params=0)
    assert len(daily) == 7
    assert stats.cv_rmse <= 0.10
    assert abs(stats.nmbe) <= 0.02


@pytest.mark.slow
def test_furnace_coefficient(learning_shifts: pd.DataFrame) -> None:
    furnace = fit_baselines(learning_shifts)["furnace"]

    assert furnace.coefs["melt_t"] == pytest.approx(720.0, abs=60.0)
    assert abs(furnace.stats.nmbe) < 1e-9


@pytest.mark.slow
def test_models_frozen(learning_story: Path) -> None:
    engine = make_engine(learning_story)
    with engine.connect() as connection:
        rows = connection.execute(
            select(baseline_model.c.group_code, baseline_model.c.trained_to)
        ).all()
    engine.dispose()

    # Seeded to day 30: the day-28 fit is the only one, and later days did not refit.
    assert sorted(rows) == sorted((group, LEARNING_DAYS) for group in BASELINE_FEATURES)


@pytest.mark.slow
def test_counterfactual_unbiased(tmp_path: Path) -> None:
    """The story's frozen models must match the plant that never changed after day 28."""
    report = seed_story(tmp_path, days=112)
    story = make_engine(report.story_path)
    with story.connect() as connection:
        models = load_models(connection)
    story.dispose()
    # The counterfactual has no events or decisions, and its days 1-28 equal the story's.
    counterfactual = make_engine(report.counterfactual_path)
    with counterfactual.connect() as connection:
        later = shift_kpis(connection, load_plant_config(), LEARNING_DAYS + 1, 111)
    counterfactual.dispose()

    expected = predict(models, later)

    daily = (
        later.assign(expected_total=expected["expected_total"])
        .groupby("date")[["kwh_total", "expected_total"]]
        .sum()
    )
    stats = fit_stats(daily["kwh_total"].to_numpy(), daily["expected_total"].to_numpy(), n_params=0)
    assert abs(stats.nmbe) <= 0.01
    assert stats.cv_rmse <= 0.05
