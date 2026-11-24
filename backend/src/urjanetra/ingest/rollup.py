"""Rollups: 15-minute intervals tagged with their tariff slot, and shift energy by load group."""

from sqlalchemy import Connection, func, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from urjanetra.domain.config import TariffConfig
from urjanetra.domain.tariff import TariffSlot, price_inr_per_kwh, slot_of
from urjanetra.domain.time import ShiftKey, shift_bounds
from urjanetra.store.tables import channel, interval_15min, reading_1min, shift_energy

# Demand and Time-of-Day billing in India use 15-minute intervals.
INTERVAL_SECONDS = 15 * 60


def rollup_15min(conn: Connection, tariff: TariffConfig, start_ts: int, end_ts: int) -> int:
    """Build (or rebuild) the 15-minute intervals that start in [start_ts, end_ts)."""
    if start_ts % INTERVAL_SECONDS or end_ts % INTERVAL_SECONDS:
        raise ValueError(f"rollup bounds must be on 15-minute marks, got {start_ts}-{end_ts}")
    bucket = (reading_1min.c.ts - reading_1min.c.ts % INTERVAL_SECONDS).label("ts_start")
    rows = conn.execute(
        select(
            reading_1min.c.channel_id,
            bucket,
            (func.sum(reading_1min.c.kw) / 60).label("kwh"),
            func.avg(reading_1min.c.kw).label("kw_avg"),
            func.max(reading_1min.c.kw).label("kw_max"),
            # AVG skips NULLs, so the minutes without reactive power do not count as zero.
            func.avg(reading_1min.c.kvar).label("kvar_avg"),
        )
        .where(
            # Naming every channel lets SQLite seek the (channel_id, ts) key instead of
            # scanning the whole table, which grows to about 1.3 million rows.
            reading_1min.c.channel_id.in_(select(channel.c.id).scalar_subquery()),
            reading_1min.c.ts >= start_ts,
            reading_1min.c.ts < end_ts,
        )
        .group_by(reading_1min.c.channel_id, bucket)
    ).all()
    if not rows:
        return 0

    insert = sqlite_insert(interval_15min)
    conn.execute(
        insert.on_conflict_do_update(
            index_elements=[interval_15min.c.channel_id, interval_15min.c.ts_start],
            set_={
                "kwh": insert.excluded.kwh,
                "kw_avg": insert.excluded.kw_avg,
                "kw_max": insert.excluded.kw_max,
                "kvar_avg": insert.excluded.kvar_avg,
                "tariff_slot": insert.excluded.tariff_slot,
            },
        ),
        [
            {
                "channel_id": row.channel_id,
                "ts_start": row.ts_start,
                "kwh": row.kwh,
                "kw_avg": row.kw_avg,
                "kw_max": row.kw_max,
                "kvar_avg": row.kvar_avg,
                "tariff_slot": slot_of(row.ts_start, tariff).value,
            }
            for row in rows
        ],
    )
    return len(rows)


def rollup_shift(conn: Connection, tariff: TariffConfig, shift: ShiftKey) -> None:
    """Energy and cost of one shift for each load group, split by tariff slot."""
    start, end = shift_bounds(shift)
    rows = conn.execute(
        select(channel.c.group_code, interval_15min.c.tariff_slot, func.sum(interval_15min.c.kwh))
        .join(channel, channel.c.id == interval_15min.c.channel_id)
        .where(interval_15min.c.ts_start >= start, interval_15min.c.ts_start < end)
        .group_by(channel.c.group_code, interval_15min.c.tariff_slot)
    ).all()
    kwh_by_group: dict[str, dict[TariffSlot, float]] = {}
    for group_code, slot, kwh in rows:
        kwh_by_group.setdefault(group_code, {})[TariffSlot(slot)] = kwh
    if not kwh_by_group:
        return

    insert = sqlite_insert(shift_energy)
    conn.execute(
        insert.on_conflict_do_update(
            index_elements=[shift_energy.c.date, shift_energy.c.shift, shift_energy.c.group_code],
            set_={
                column: insert.excluded[column]
                for column in ("kwh", "peak_kwh", "solar_kwh", "normal_kwh", "cost_inr")
            },
        ),
        [
            {
                "date": shift.date.isoformat(),
                "shift": shift.shift,
                "group_code": group_code,
                "kwh": sum(by_slot.values()),
                "peak_kwh": by_slot.get(TariffSlot.PEAK, 0.0),
                "solar_kwh": by_slot.get(TariffSlot.SOLAR, 0.0),
                "normal_kwh": by_slot.get(TariffSlot.NORMAL, 0.0),
                "cost_inr": sum(
                    kwh * price_inr_per_kwh(slot, tariff) for slot, kwh in by_slot.items()
                ),
            }
            for group_code, by_slot in kwh_by_group.items()
        ],
    )
