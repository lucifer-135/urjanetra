from pathlib import Path

import pytest

from urjanetra.runtime.story import seed_story

# Past the learning phase (days 1-28) and event E4 (day 49), so the frozen baseline, the rule
# references and the story's first waste events all exist.
DEMO_STORY_DAYS = 50


@pytest.fixture(scope="session")
def demo_story(tmp_path_factory: pytest.TempPathFactory) -> Path:
    folder = tmp_path_factory.mktemp("demo")
    return seed_story(folder, days=DEMO_STORY_DAYS).story_path
