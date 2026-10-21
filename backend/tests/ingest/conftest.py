from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Connection

from urjanetra.domain.config import load_plant_config
from urjanetra.store.db import create_schema, load_reference_data, make_engine


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[Connection]:
    engine = make_engine(tmp_path / "test.sqlite")
    create_schema(engine)
    with engine.begin() as connection:
        load_reference_data(connection, load_plant_config())
        yield connection
    engine.dispose()
