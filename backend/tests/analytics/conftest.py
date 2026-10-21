from pathlib import Path

import pytest

from urjanetra.domain.time import LEARNING_DAYS
from urjanetra.runtime.story import seed_story


@pytest.fixture(scope="session")
def learning_story(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The story seeded two days past the learning phase, so the frozen baseline exists."""
    folder = tmp_path_factory.mktemp("learning")
    return seed_story(folder, days=LEARNING_DAYS + 2).story_path
