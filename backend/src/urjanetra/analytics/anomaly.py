"""Anomaly detection on the auxiliary loads (ARCHITECTURE.md section 6.7, DECISIONS.md D09).

One Isolation Forest per channel finds unusual loads that no rule describes, such as a ruptured
air hose (event E1). The forest does not see raw power. It sees how far each 15-minute slot is
from what the learning phase (days 1-28) recorded at the same time of day on the same kind of
day, in tolerance units, and it is trained on those deviations widened by one unit. Two reasons:
the meters are so steady that raw normal levels form very tight clusters, and an Isolation
Forest scores a point far outside a tight cluster no lower than the cluster's edge; and rare but
normal moments (a Sunday break slot) would otherwise look unusual.

Only extra load is unusual: approved savings lower the load and must not raise alerts. The
furnaces are left out because their load follows the melting plan, which the scheduler changes
on purpose, and the incomer because it is the sum of the others.
"""

import json
from dataclasses import dataclass, field

import numpy as np
import numpy.typing as npt
import pandas as pd
from sklearn.ensemble import IsolationForest
from sqlalchemy import Connection, func, select

from urjanetra.analytics.rules import WasteEventDraft
from urjanetra.domain.config import TariffConfig
from urjanetra.domain.tariff import day_segments, price_inr_per_kwh
from urjanetra.domain.time import day_indices, is_working_day, minutes_of_day
from urjanetra.ingest.rollup import INTERVAL_SECONDS
from urjanetra.store.tables import channel, reading_1min, waste_event

FloatArray = npt.NDArray[np.float64]

ANOMALY_CHANNELS = ("AIR", "SAND", "FETT", "PUMP", "MISC")
FEATURE_COLUMNS = ["channel", "slot_ts", "mean_kw", "max_kw", "std_kw", "working", "slot_of_day"]
POWER_FEATURES = ("mean_kw", "max_kw", "std_kw")
_DEVIATION_COLUMNS = ["mean_dev", "max_dev", "std_dev"]
CONTEXT = ["channel", "working", "slot_of_day"]
MINUTES_PER_SLOT = INTERVAL_SECONDS // 60
# A change smaller than about 3% of a load's running power (meter error, the weather's slow
# effect on pumps and compressors) is normal.
TOLERANCE_SHARE = 0.03
WIDENED_COPIES = 5
MEDIUM_PERCENTILE = 1.0
HIGH_PERCENTILE = 0.2
# Slots within this many units on every feature are clearly normal, so the forest is only
# asked to grade the others, which keeps scoring fast after every window. The forest's 1%
# boundary lies near 4.8 units, because training adds one unit of spread to the observed one.
CANDIDATE_UNITS = 2.5
MIN_SLOTS = 2
# One occurrence continues through up to an hour of normal slots (a break, a furnace pause),
# so it closes once no unusual slot has been seen for 75 minutes.
GAP_SLOTS = 4
CLOSE_AFTER_SECONDS = (GAP_SLOTS + 1) * INTERVAL_SECONDS
# Scoring after a window looks back far enough to see an occurrence close.
LOOKBACK_SECONDS = CLOSE_AFTER_SECONDS + MIN_SLOTS * INTERVAL_SECONDS
# A run must use at least one tolerance unit more than normal on average.
MIN_EXTRA_UNITS = 1.0
# A load below this is off.
OFF_KW = 1.0


@dataclass(frozen=True)
class ChannelModel:
    forest: IsolationForest
    medium_threshold: float
    high_threshold: float
    # Forest scores by deviation. Live mode looks back over the same slots after every
    # 15-minute window, and each call to the forest costs about the same however few slots it
    # grades, so a slot is graded once.
    scored: dict[tuple[float, ...], float] = field(default_factory=dict, compare=False, repr=False)


@dataclass(frozen=True)
class AnomalyModels:
    # Expected power and tolerance for each channel, kind of day and slot of the day.
    reference: pd.DataFrame
    channels: dict[str, ChannelModel]

    def thresholds(self) -> dict[str, tuple[float, float]]:
        return {
            code: (model.medium_threshold, model.high_threshold)
            for code, model in self.channels.items()
        }


def features_15min(conn: Connection, from_ts: int, to_ts: int) -> pd.DataFrame:
    """Power features of each complete 15-minute slot in [from_ts, to_ts), per channel."""
    slot = (reading_1min.c.ts - reading_1min.c.ts % INTERVAL_SECONDS).label("slot_ts")
    rows = conn.execute(
        select(
            channel.c.code,
            slot,
            func.avg(reading_1min.c.kw),
            func.max(reading_1min.c.kw),
            func.avg(reading_1min.c.kw * reading_1min.c.kw),
        )
        .join(channel, channel.c.id == reading_1min.c.channel_id)
        .where(
            channel.c.code.in_(ANOMALY_CHANNELS),
            reading_1min.c.ts >= from_ts,
            reading_1min.c.ts < to_ts,
        )
        .group_by(channel.c.code, slot)
        .having(func.count() == MINUTES_PER_SLOT)
    ).all()
    frame = pd.DataFrame(rows, columns=["channel", "slot_ts", "mean_kw", "max_kw", "mean_sq"])
    # A slot that starts before from_ts is incomplete in this range.
    frame = frame[frame["slot_ts"] >= from_ts].sort_values(["channel", "slot_ts"])
    slots = frame["slot_ts"].to_numpy(dtype=np.int64)
    working_days = {day for day in np.unique(day_indices(slots)).tolist() if is_working_day(day)}
    frame["std_kw"] = np.sqrt(np.clip(frame["mean_sq"] - frame["mean_kw"] ** 2, 0.0, None))
    frame["working"] = np.isin(day_indices(slots), list(working_days)).astype(float)
    frame["slot_of_day"] = minutes_of_day(slots) // MINUTES_PER_SLOT
    return frame[FEATURE_COLUMNS].reset_index(drop=True)


def train_anomaly(features: pd.DataFrame, seed: int) -> AnomalyModels:
    """Learn the normal level of each slot and one forest per channel from `features`."""
    reference = _reference(features)
    deviations = _deviations(features, reference)
    rng = np.random.default_rng(seed)
    channels = {}
    for code, rows in deviations.groupby("channel"):
        observed = rows[_DEVIATION_COLUMNS].to_numpy(dtype=float)
        # Widening by one tolerance unit teaches the forest how large normal deviations are.
        widened = np.concatenate(
            [observed + rng.normal(0.0, 1.0, observed.shape) for _ in range(WIDENED_COPIES)]
        )
        forest = IsolationForest(n_estimators=200, random_state=seed).fit(widened)
        scores = forest.score_samples(widened)
        channels[str(code)] = ChannelModel(
            forest=forest,
            medium_threshold=float(np.percentile(scores, MEDIUM_PERCENTILE)),
            high_threshold=float(np.percentile(scores, HIGH_PERCENTILE)),
        )
    return AnomalyModels(reference=reference, channels=channels)


def anomaly_events(
    models: AnomalyModels, features: pd.DataFrame, tariff: TariffConfig
) -> list[WasteEventDraft]:
    """An "Unusual load" draft for each occurrence of unusual slots in `features`.

    An occurrence starts with two consecutive unusual slots and continues through short normal
    gaps. One that may still be going on at the end of `features` has no end.
    """
    deviations = _deviations(features, models.reference)
    prices = _slot_prices(tariff)
    drafts = []
    for code, rows in deviations.groupby("channel"):
        model = models.channels.get(str(code))
        if model is None:
            continue
        rows = rows.sort_values("slot_ts")
        scores = _scores(model, rows[_DEVIATION_COLUMNS].to_numpy(dtype=float))
        unusual = (scores < model.medium_threshold) & (rows["mean_dev"].to_numpy() > 0)
        last_end = int(rows["slot_ts"].iloc[-1]) + INTERVAL_SECONDS
        for first, last in _occurrences(rows["slot_ts"].to_numpy(dtype=np.int64), unusual):
            in_run = np.zeros(len(rows), dtype=bool)
            in_run[first : last + 1] = unusual[first : last + 1]
            run = rows[in_run]
            # An unusual pattern without real extra energy is not waste.
            if run["mean_dev"].mean() < MIN_EXTRA_UNITS:
                continue
            run_scores = scores[in_run]
            start_ts = int(run["slot_ts"].iloc[0])
            end_ts = int(run["slot_ts"].iloc[-1]) + INTERVAL_SECONDS
            extra_kw = float((run["mean_kw"] - run["mean_kw_ref"]).mean())
            kwh_per_day = extra_kw * 24
            slot_prices = prices[run["slot_of_day"].to_numpy(dtype=np.int64)]
            drafts.append(
                WasteEventDraft(
                    rule_code="ANOMALY",
                    channel=str(code),
                    start_ts=start_ts,
                    detected_ts=start_ts + MIN_SLOTS * INTERVAL_SECONDS,
                    end_ts=end_ts if last_end >= end_ts + CLOSE_AFTER_SECONDS else None,
                    kwh_per_day=kwh_per_day,
                    inr_per_day=kwh_per_day * float(slot_prices.mean()),
                    confidence="high" if (run_scores < model.high_threshold).any() else "medium",
                    evidence={
                        "extra_kw": extra_kw,
                        "expected_kw": float(run["mean_kw_ref"].mean()),
                        "slots": len(run),
                        "lowest_score": float(run_scores.min()),
                        "last_unusual_ts": float(end_ts),
                    },
                )
            )
    return drafts


def _reference(features: pd.DataFrame) -> pd.DataFrame:
    """Median of each feature per context, and its tolerance unit: the larger of the
    feature's learned spread and 3% of the channel's running power."""
    reference = (
        features.groupby(CONTEXT)[list(POWER_FEATURES)]
        .median()
        .rename(columns={name: f"{name}_ref" for name in POWER_FEATURES})
        .reset_index()
    )
    with_ref = features.merge(reference, on=CONTEXT)
    for name in POWER_FEATURES:
        with_ref[f"{name}_spread"] = (with_ref[name] - with_ref[f"{name}_ref"]).abs()
    spread_columns = [f"{name}_spread" for name in POWER_FEATURES]
    spread = with_ref.groupby(CONTEXT)[spread_columns].median().reset_index()
    running = features[features["mean_kw"] > OFF_KW].groupby("channel")["mean_kw"].median()
    reference = reference.merge(spread, on=CONTEXT)
    floor = reference["channel"].map(running).fillna(OFF_KW) * TOLERANCE_SHARE
    for name in POWER_FEATURES:
        # 1.4826 turns a median absolute deviation into a standard deviation for normal noise.
        reference[f"{name}_unit"] = np.maximum(1.4826 * reference[f"{name}_spread"], floor)
    return reference.drop(columns=spread_columns)


def _deviations(features: pd.DataFrame, reference: pd.DataFrame) -> pd.DataFrame:
    frame = features.merge(reference, on=CONTEXT, how="left")
    unknown = frame["mean_kw_unit"].isna()
    if unknown.any():
        missing = frame.loc[unknown, "channel"].unique().tolist()
        raise ValueError(f"no learned reference for some slots of {', '.join(missing)}")
    for name, column in zip(POWER_FEATURES, _DEVIATION_COLUMNS, strict=True):
        frame[column] = (frame[name] - frame[f"{name}_ref"]) / frame[f"{name}_unit"]
    return frame


def _scores(model: ChannelModel, deviations: FloatArray) -> FloatArray:
    """Forest scores, with clearly normal slots given a score above every threshold.

    Only slots with extra load and a deviation of at least CANDIDATE_UNITS are graded.
    """
    scores = np.zeros(len(deviations))
    extra_load = deviations[:, 0] > 0
    candidates = np.flatnonzero(extra_load & (np.abs(deviations).max(axis=1) >= CANDIDATE_UNITS))
    keys = [tuple(row) for row in deviations[candidates].tolist()]
    new = [position for position, key in enumerate(keys) if key not in model.scored]
    if new:
        graded = model.forest.score_samples(deviations[candidates[new]])
        model.scored.update(zip((keys[position] for position in new), graded.tolist(), strict=True))
    scores[candidates] = [model.scored[key] for key in keys]
    return scores


def _occurrences(
    slot_ts: npt.NDArray[np.int64], unusual: npt.NDArray[np.bool_]
) -> list[tuple[int, int]]:
    """(first, last) row positions of each occurrence: unusual slots no more than GAP_SLOTS
    normal slots apart, from the first two consecutive ones."""
    positions = np.flatnonzero(unusual)
    if positions.size == 0:
        return []
    normal_between = np.diff(slot_ts[positions]) // INTERVAL_SECONDS - 1
    occurrences = []
    for group in np.split(positions, np.flatnonzero(normal_between > GAP_SLOTS) + 1):
        consecutive = np.flatnonzero(np.diff(slot_ts[group]) == INTERVAL_SECONDS)
        if consecutive.size:
            occurrences.append((int(group[consecutive[0]]), int(group[-1])))
    return occurrences


def close_quiet_events(conn: Connection, end_ts: int) -> list[WasteEventDraft]:
    """Drafts that close open "Unusual load" events with no unusual slot for CLOSE_AFTER."""
    rows = conn.execute(
        select(waste_event, channel.c.code)
        .join(channel, channel.c.id == waste_event.c.channel_id)
        .where(waste_event.c.rule_code == "ANOMALY", waste_event.c.end_ts.is_(None))
    ).mappings()
    drafts = []
    for row in rows:
        evidence = json.loads(row["evidence_json"])
        last_unusual = int(evidence.get("last_unusual_ts", row["start_ts"]))
        if last_unusual + CLOSE_AFTER_SECONDS > end_ts:
            continue
        drafts.append(
            WasteEventDraft(
                rule_code="ANOMALY",
                channel=row["code"],
                start_ts=row["start_ts"],
                detected_ts=row["detected_ts"],
                end_ts=last_unusual,
                kwh_per_day=row["kwh_per_day"],
                inr_per_day=row["inr_per_day"],
                confidence=row["confidence"],
                evidence=evidence,
            )
        )
    return drafts


def _slot_prices(tariff: TariffConfig) -> FloatArray:
    """Tariff price of each 15-minute slot of the day."""
    by_minute = np.zeros(24 * 60)
    for segment in day_segments(tariff):
        by_minute[segment.start_minute : segment.end_minute] = price_inr_per_kwh(
            segment.slot, tariff
        )
    return by_minute.reshape(-1, MINUTES_PER_SLOT).mean(axis=1)
