"""Shift-level baseline: one least-squares model per load group (ARCHITECTURE.md section 6.6).

The models learn the plant before any change, from the shifts of days 1-28, and are then frozen.
The expected energy they give for later shifts is the baseline that savings are verified against.
"""

import datetime as dt
import json
import math
from dataclasses import asdict, dataclass

import numpy as np
import numpy.typing as npt
import pandas as pd
from sklearn.linear_model import LinearRegression
from sqlalchemy import Connection, delete, insert, select

from urjanetra.domain.time import SIM_DAY_1
from urjanetra.store.tables import baseline_model

FloatArray = npt.NDArray[np.float64]

# Furnace energy follows the tonnes melted; the other loads follow the working hours, the
# day's moulding and the weather. The sand plant and fettling do not depend on the weather:
# with a temperature term they learn "cooler night shift, no fettling" instead, and then
# expect about 30% too much energy once the season warms up.
BASELINE_FEATURES: dict[str, list[str]] = {
    "furnace": ["melt_t", "sg_share"],
    "air": ["working", "moulding_t", "ambient_c"],
    "sand_fettling": ["working", "moulding_t"],
    "lighting_misc": ["working", "moulding_t", "ambient_c"],
    "pumps": ["working", "ambient_c"],
}
# Target R1 tests the baseline on the last week of learning after training on the first three.
HOLDOUT_FIRST_DAY = 22


@dataclass(frozen=True)
class FitStats:
    r2: float
    cv_rmse: float
    nmbe: float
    n: int


@dataclass(frozen=True)
class GroupBaseline:
    group: str
    features: list[str]
    intercept: float
    coefs: dict[str, float]
    # Fit to the training shifts, and to the training days (shift values summed by date).
    stats: FitStats
    day_stats: FitStats
    trained_from: int
    trained_to: int


def fit_stats(actual: FloatArray, predicted: FloatArray, n_params: int) -> FitStats:
    """R², CV(RMSE) and NMBE as in ASHRAE Guideline 14, with n − p degrees of freedom."""
    n = len(actual)
    if n <= n_params:
        raise ValueError(f"fit statistics need more values than parameters, got {n} and {n_params}")
    mean = float(actual.mean())
    if mean <= 0:
        raise ValueError(f"fit statistics need a positive mean, got {mean}")
    residuals = actual - predicted
    squared_error = float((residuals**2).sum())
    total_variation = float(((actual - mean) ** 2).sum())
    if total_variation == 0:
        raise ValueError("R² is undefined when every actual value is the same")
    return FitStats(
        r2=1 - squared_error / total_variation,
        cv_rmse=math.sqrt(squared_error / (n - n_params)) / mean,
        nmbe=float(residuals.sum()) / ((n - n_params) * mean),
        n=n,
    )


def fit_baselines(shift_df: pd.DataFrame) -> dict[str, GroupBaseline]:
    """Fit each load group's model to the shifts in `shift_df` (rows from `shift_kpis`)."""
    if shift_df.empty:
        raise ValueError("there are no shifts to train the baseline on")
    days = [_day_number(day) for day in shift_df["date"]]
    models = {}
    for group, features in BASELINE_FEATURES.items():
        actual = shift_df[f"kwh_{group}"].to_numpy(dtype=float)
        regression = LinearRegression().fit(shift_df[features].to_numpy(dtype=float), actual)
        intercept = float(regression.intercept_)
        coefs = {name: float(coef) for name, coef in zip(features, regression.coef_, strict=True)}
        predicted = _expected_kwh(intercept, coefs, shift_df)
        daily = (
            pd.DataFrame({"date": shift_df["date"], "actual": actual, "predicted": predicted})
            .groupby("date")
            .sum()
        )
        n_params = len(features) + 1
        models[group] = GroupBaseline(
            group=group,
            features=features,
            intercept=intercept,
            coefs=coefs,
            stats=fit_stats(actual, predicted, n_params),
            day_stats=fit_stats(
                daily["actual"].to_numpy(dtype=float),
                daily["predicted"].to_numpy(dtype=float),
                n_params,
            ),
            trained_from=min(days),
            trained_to=max(days),
        )
    return models


def holdout_stats(learning_shifts: pd.DataFrame) -> FitStats:
    """Daily plant energy on days 22-28 as predicted by a baseline trained on days 1-21."""
    split = SIM_DAY_1 + dt.timedelta(days=HOLDOUT_FIRST_DAY - 1)
    training = learning_shifts[learning_shifts["date"] < split]
    held_out = learning_shifts[learning_shifts["date"] >= split]
    expected = predict(fit_baselines(training), held_out)
    daily = (
        held_out.assign(expected_total=expected["expected_total"])
        .groupby("date")[["kwh_total", "expected_total"]]
        .sum()
    )
    # The held-out days were not used for fitting, so no degrees of freedom are deducted.
    return fit_stats(
        daily["kwh_total"].to_numpy(dtype=float),
        daily["expected_total"].to_numpy(dtype=float),
        n_params=0,
    )


def predict(models: dict[str, GroupBaseline], shift_df: pd.DataFrame) -> pd.DataFrame:
    """Expected kWh of each load group for each shift, their total and the shift's EPI.

    The energy performance index (EPI) is actual plant kWh ÷ expected kWh: above 1 means the
    shift used more energy than the baseline expects for its production and conditions.
    """
    expected = pd.DataFrame({"date": shift_df["date"], "shift": shift_df["shift"]})
    for group, model in models.items():
        expected[f"expected_{group}"] = _expected_kwh(model.intercept, model.coefs, shift_df)
    expected["expected_total"] = expected[[f"expected_{group}" for group in models]].sum(axis=1)
    expected["epi"] = (shift_df["kwh_total"] / expected["expected_total"]).where(
        expected["expected_total"] > 0
    )
    return expected


def store_models(conn: Connection, models: dict[str, GroupBaseline]) -> None:
    """Replace the stored baseline with these models."""
    conn.execute(delete(baseline_model))
    conn.execute(
        insert(baseline_model),
        [
            {
                "group_code": model.group,
                "trained_from": model.trained_from,
                "trained_to": model.trained_to,
                "coef_json": json.dumps(
                    {"features": model.features, "intercept": model.intercept, "coefs": model.coefs}
                ),
                "stats_json": json.dumps(
                    {"shift": asdict(model.stats), "day": asdict(model.day_stats)}
                ),
            }
            for model in models.values()
        ],
    )


def load_models(conn: Connection) -> dict[str, GroupBaseline]:
    """The stored baseline by load group; empty until the learning phase has ended."""
    models = {}
    for row in conn.execute(select(baseline_model).order_by(baseline_model.c.id)).mappings():
        coef, stats = json.loads(row["coef_json"]), json.loads(row["stats_json"])
        models[row["group_code"]] = GroupBaseline(
            group=row["group_code"],
            features=coef["features"],
            intercept=coef["intercept"],
            coefs=coef["coefs"],
            stats=FitStats(**stats["shift"]),
            day_stats=FitStats(**stats["day"]),
            trained_from=row["trained_from"],
            trained_to=row["trained_to"],
        )
    return models


def _expected_kwh(intercept: float, coefs: dict[str, float], frame: pd.DataFrame) -> FloatArray:
    expected = np.full(len(frame), intercept)
    for name, coef in coefs.items():
        expected += coef * frame[name].to_numpy(dtype=float)
    return expected


def _day_number(day_date: dt.date) -> int:
    return (day_date - SIM_DAY_1).days + 1
