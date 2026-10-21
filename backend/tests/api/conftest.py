import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from urjanetra.api.app import create_app
from urjanetra.runtime.story import seed_story
from urjanetra.settings import Settings

SEEDED_DAYS = 2


@pytest.fixture(scope="session")
def seeded_story(tmp_path_factory: pytest.TempPathFactory) -> Path:
    folder = tmp_path_factory.mktemp("seed")
    return seed_story(folder, days=SEEDED_DAYS).story_path


@pytest.fixture
def client(tmp_path: Path, seeded_story: Path) -> Iterator[TestClient]:
    shutil.copyfile(seeded_story, tmp_path / "story.sqlite")
    app = create_app(Settings(data_dir=tmp_path, frontend_dist=tmp_path / "no-frontend"))
    with TestClient(app) as test_client:
        yield test_client
