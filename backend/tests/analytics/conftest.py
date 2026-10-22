from pathlib import Path

import pytest

from urjanetra.runtime.story import SeedReport


@pytest.fixture(scope="session")
def demo_story(full_seed: SeedReport) -> Path:
    return full_seed.story_path


@pytest.fixture(scope="session")
def counterfactual_story(full_seed: SeedReport) -> Path:
    return full_seed.counterfactual_path
