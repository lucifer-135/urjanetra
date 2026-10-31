"""The models learned from days 1-28, saved when the story is seeded.

Training the anomaly forests takes seconds on the hosted server, so the server loads the copy
the seed saved instead of training them again on the first step in Live mode. The file is
written by `urjanetra seed` into the server's own data folder; nothing else is unpickled.
"""

import logging
import pickle
from dataclasses import dataclass
from pathlib import Path

import sklearn

from urjanetra.analytics.anomaly import AnomalyModels
from urjanetra.analytics.health import HealthyRef

LEARNED_FILE = "learned.pickle"

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class LearnedModels:
    anomaly_models: AnomalyModels | None
    healthy_refs: dict[str, HealthyRef] | None


NOTHING_LEARNED = LearnedModels(anomaly_models=None, healthy_refs=None)


def save_learned(data_dir: Path, learned: LearnedModels) -> None:
    payload = {"sklearn": sklearn.__version__, "models": learned}
    (data_dir / LEARNED_FILE).write_bytes(pickle.dumps(payload))


def load_learned(data_dir: Path) -> LearnedModels:
    """The saved models, or nothing when there is no file or it is from another scikit-learn.

    Without them the first Live-mode step trains the models again, which is slower but right.
    """
    path = data_dir / LEARNED_FILE
    if not path.exists():
        return NOTHING_LEARNED
    payload = pickle.loads(path.read_bytes())
    # A forest pickled by another scikit-learn version may not load correctly.
    if payload["sklearn"] != sklearn.__version__:
        logger.warning(
            "Ignoring %s: saved by scikit-learn %s, running %s. Seed again to save it anew.",
            path,
            payload["sklearn"],
            sklearn.__version__,
        )
        return NOTHING_LEARNED
    learned: LearnedModels = payload["models"]
    return learned
