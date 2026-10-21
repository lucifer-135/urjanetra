"""Database engine, schema creation and reference data."""

import re
from pathlib import Path

from sqlalchemy import Connection, Engine, create_engine, event, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.engine.interfaces import DBAPIConnection
from sqlalchemy.pool import ConnectionPoolEntry

from urjanetra.domain.config import PlantConfig
from urjanetra.domain.time import PLANT_TZ
from urjanetra.store.tables import channel, metadata, motor, plant


def make_engine(path: Path) -> Engine:
    """SQLite engine with WAL mode (readers never block the writer) and foreign keys on."""
    engine = create_engine(f"sqlite:///{path.as_posix()}")

    @event.listens_for(engine, "connect")
    def _configure(dbapi_connection: DBAPIConnection, _record: ConnectionPoolEntry) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine


def create_schema(engine: Engine) -> None:
    metadata.create_all(engine)


def load_reference_data(conn: Connection, plant_config: PlantConfig) -> None:
    """Insert the plant, its channels and its motors. Safe to call again."""
    conn.execute(
        sqlite_insert(plant)
        .values(
            id=_slug(plant_config.name),
            name=plant_config.name,
            timezone=str(PLANT_TZ),
            config_json=plant_config.model_dump_json(),
        )
        .on_conflict_do_nothing()
    )
    conn.execute(
        sqlite_insert(channel).on_conflict_do_nothing(),
        [
            {
                "code": ch.code,
                "name": ch.name,
                "group_code": ch.group,
                "rated_kw": None,
                "is_derived": ch.derived,
            }
            for ch in plant_config.channels
        ],
    )
    channel_ids = {code: id_ for code, id_ in conn.execute(select(channel.c.code, channel.c.id))}
    conn.execute(
        sqlite_insert(motor).on_conflict_do_nothing(),
        [
            {
                "id": m.id,
                "channel_id": channel_ids[m.channel],
                "name": m.name,
                "warn_mm_s": m.warn_mm_s,
                "alarm_mm_s": m.alarm_mm_s,
            }
            for m in plant_config.motors
        ],
    )


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
