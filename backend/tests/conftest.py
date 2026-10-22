from collections.abc import Callable, Iterator
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import Connection

from urjanetra.domain.config import load_plant_config
from urjanetra.runtime.story import SeedReport, seed_story
from urjanetra.store.db import create_schema, load_reference_data, make_engine


@pytest.fixture
def plant_ts() -> Callable[[int, int, int, int, int], int]:
    """Turn a plant wall-clock time (Asia/Kolkata) into UTC Unix seconds."""
    plant_tz = ZoneInfo("Asia/Kolkata")

    def make(year: int, month: int, day: int, hour: int, minute: int) -> int:
        return int(datetime(year, month, day, hour, minute, tzinfo=plant_tz).timestamp())

    return make


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[Connection]:
    """An empty store with the plant's reference data, inside one transaction."""
    engine = make_engine(tmp_path / "test.sqlite")
    create_schema(engine)
    with engine.begin() as connection:
        load_reference_data(connection, load_plant_config())
        yield connection
    engine.dispose()


@pytest.fixture(scope="session")
def full_seed(tmp_path_factory: pytest.TempPathFactory) -> SeedReport:
    """The whole 16-week story and its counterfactual, seeded once for every slow test."""
    return seed_story(tmp_path_factory.mktemp("full-seed"))
