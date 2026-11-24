"""The incomer's power factor and 15-minute kVA demand over a period, day by day.

Only complete 15-minute intervals that report reactive power count. A block's kVA is taken
from its average kW and kVAr, the way a billing meter records maximum demand.
"""

import datetime as dt
import math
from dataclasses import dataclass

from sqlalchemy import Connection, select

from urjanetra.domain.power import apparent_kva, power_factor
from urjanetra.domain.time import day_date, day_index
from urjanetra.ingest.rollup import INTERVAL_SECONDS
from urjanetra.store.tables import channel, interval_15min


@dataclass(frozen=True)
class DemandPeriod:
    """Power factor and highest kVA block; None when no interval reports reactive power."""

    power_factor: float | None
    max_kva: float | None
    max_kva_ts: int | None


@dataclass(frozen=True)
class DemandDay(DemandPeriod):
    date: dt.date


@dataclass
class _Totals:
    kwh: float = 0.0
    kvarh: float = 0.0
    max_kva: float = -math.inf
    max_kva_ts: int | None = None

    def add(self, ts: int, kw: float, kvar: float) -> None:
        self.kwh += kw * INTERVAL_SECONDS / 3600
        self.kvarh += kvar * INTERVAL_SECONDS / 3600
        kva = apparent_kva(kw, kvar)
        if kva > self.max_kva:
            self.max_kva, self.max_kva_ts = kva, ts

    def period(self) -> DemandPeriod:
        if self.max_kva_ts is None:
            return DemandPeriod(None, None, None)
        return DemandPeriod(power_factor(self.kwh, self.kvarh), self.max_kva, self.max_kva_ts)


def incomer_demand(
    conn: Connection, from_ts: int, until_ts: int
) -> tuple[DemandPeriod, list[DemandDay]]:
    """The whole period's figures, and each day's, from complete intervals before `until_ts`."""
    incomer = select(channel.c.id).where(channel.c.code == "INC").scalar_subquery()
    rows = conn.execute(
        select(interval_15min.c.ts_start, interval_15min.c.kw_avg, interval_15min.c.kvar_avg)
        .where(
            interval_15min.c.channel_id == incomer,
            interval_15min.c.ts_start >= from_ts,
            interval_15min.c.ts_start + INTERVAL_SECONDS <= until_ts,
            interval_15min.c.kvar_avg.is_not(None),
        )
        .order_by(interval_15min.c.ts_start)
    ).all()
    whole = _Totals()
    by_day: dict[int, _Totals] = {}
    for ts, kw, kvar in rows:
        whole.add(ts, kw, kvar)
        by_day.setdefault(day_index(ts), _Totals()).add(ts, kw, kvar)
    days = []
    for day, totals in sorted(by_day.items()):
        period = totals.period()
        days.append(
            DemandDay(period.power_factor, period.max_kva, period.max_kva_ts, date=day_date(day))
        )
    return whole.period(), days
