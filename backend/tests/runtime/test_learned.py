import logging
import pickle
from pathlib import Path

import pandas as pd
import pytest

from urjanetra.analytics.anomaly import AnomalyModels, features_15min, train_anomaly
from urjanetra.domain.time import LEARNING_DAYS, day_start_ts
from urjanetra.runtime.learned import LEARNED_FILE, LearnedModels, load_learned, save_learned
from urjanetra.runtime.story import SeedReport, seed_story
from urjanetra.store.db import make_engine

SEED = 42


def test_saved_models_load_back(tmp_path: Path) -> None:
    models = AnomalyModels(reference=pd.DataFrame(), channels={})

    save_learned(tmp_path, LearnedModels(anomaly_models=models, healthy_refs={}))
    loaded = load_learned(tmp_path)

    assert loaded.anomaly_models is not None
    assert loaded.anomaly_models.thresholds() == {}
    assert loaded.healthy_refs == {}


def test_no_file_means_nothing_learned(tmp_path: Path) -> None:
    assert load_learned(tmp_path) == LearnedModels(anomaly_models=None, healthy_refs=None)


def test_a_file_from_another_scikit_learn_is_ignored(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    (tmp_path / LEARNED_FILE).write_bytes(
        pickle.dumps({"sklearn": "0.0", "models": LearnedModels(None, {})})
    )

    with caplog.at_level(logging.WARNING):
        loaded = load_learned(tmp_path)

    assert loaded == LearnedModels(anomaly_models=None, healthy_refs=None)
    assert "0.0" in caplog.text


def test_a_short_seed_saves_nothing_learned(tmp_path: Path) -> None:
    # Two days end inside the learning phase, so there is nothing to save yet.
    seed_story(tmp_path, days=2)

    assert load_learned(tmp_path) == LearnedModels(anomaly_models=None, healthy_refs=None)


@pytest.mark.slow
def test_the_seed_saves_the_models_live_mode_would_train(full_seed: SeedReport) -> None:
    loaded = load_learned(full_seed.story_path.parent)
    engine = make_engine(full_seed.story_path)
    with engine.connect() as conn:
        training = features_15min(conn, day_start_ts(1), day_start_ts(LEARNING_DAYS + 1))
    engine.dispose()

    assert loaded.anomaly_models is not None
    assert loaded.anomaly_models.thresholds() == train_anomaly(training, SEED).thresholds()
    assert loaded.healthy_refs is not None
