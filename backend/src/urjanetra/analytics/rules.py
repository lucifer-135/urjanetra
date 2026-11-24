"""Engineering waste rules (ARCHITECTURE.md section 6.7).

Window rules run after every pipeline window. W-AIR-BREAK (compressor running in a break or on
a non-working day) and W-IDLE (sand plant or fettling running on a non-working day) are basic
alarms from day 1, using the running levels in plant.yaml until the references are learned.
W-AIR-LEAK joins them once the references exist.

Daily rules run at midnight once the references exist (from day 29) and look back over the last
7 days: W-HOLD, W-LID, W-PART, W-PEAK, W-IDLE (idle running between batches), W-PUMP and
W-LIGHT. A daily rule whose condition no longer holds closes its open event.

Two power rules also run after every window from day 1, because they need no learned
reference: W-PF (the incomer's power factor too low) and W-KVA (a 15-minute block heading above
the maximum demand target).

An event's kWh and â‚¹ per day are the expected saving per working day of acting on it.
"""

import json
import math
from dataclasses import asdict, dataclass
from typing import Literal

import numpy as np
import numpy.typing as npt
from sqlalchemy import Connection, insert, select, update

from urjanetra.domain.config import PlantConfig, TariffConfig
from urjanetra.domain.power import BLOCK_MINUTES, power_factor, projected_block_kva
from urjanetra.domain.tariff import TariffSlot, day_segments, price_inr_per_kwh
from urjanetra.domain.time import (
    day_index,
    day_indices,
    day_start_ts,
    is_working_day,
    minutes_of_day,
    minutes_since_midnight,
)
from urjanetra.store.tables import channel, heat, reading_1min, waste_event

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]
BoolArray = npt.NDArray[np.bool_]

# Rule conditions from ARCHITECTURE.md section 6.7.
AIR_BREAK_MIN = 15
IDLE_MIN = 10
LEAK_SHARE_LIMIT = 0.15
HOLD_MARGIN_MIN = 5
LID_EXTRA_KW = 30.0
LID_MIN = 5
PART_CHARGE_SHARE = 0.95
PEAK_SHARE_LIMIT = 0.15
PUMP_OFF_MIN = 60
LIGHT_DAY_TO_NIGHT = 0.8
# A furnace practice rule fires when at least this share of the recent heats break it, so one
# slow heat after the practice has been fixed is not an alert.
HEAT_SHARE_LIMIT = 0.25
# The leak share is measured over the production minutes of the last hour, which needs
# at least half an hour of them.
LEAK_LOOKBACK_MIN = 60
LEAK_MIN_PRODUCTION_MIN = 30
LOOKBACK_DAYS = 7
# Lighting at night, from 22:00 to 05:00, is the reference for daylight hours.
NIGHT_START_MIN, NIGHT_END_MIN = 22 * 60, 5 * 60
# A heat is tapped at most this long after it starts, so its holding minutes are in range.
HEAT_MAX_SECONDS = 4 * 3600

# W-PF judges the incomer's power factor over the last hour's loaded minutes, which needs at
# least half an hour of them: a lightly loaded plant's power factor says little about the panel.
PF_LOOKBACK_MIN = 60
PF_MIN_LOADED_MIN = 30
PF_LOADED_KW = 200.0
# W-KVA projects a 15-minute block's demand from its fifth minute on.
KVA_MIN_BLOCK_MIN = 5

MINUTE = 60
BLOCK_SECONDS = BLOCK_MINUTES * MINUTE
DAY_SECONDS = 86_400
OFF_KW = 1.0

Confidence = Literal["high", "medium"]


@dataclass(frozen=True)
class RuleReferences:
    """What normal looks like, learned from the learning phase (days 1-28)."""

    best_quartile_hold_min: float
    lid_closed_holding_kw: float
    # Power of the sand plant and fettling motors running unloaded, and loaded.
    no_load_kw: dict[str, float]
    loaded_kw: dict[str, float]
    compressor_loaded_kw: float
    # Compressor power when it runs with no air used: in breaks or on non-working days.
    compressor_idle_kw: float
    compressor_hours_per_working_day: float
    lighting_night_kw: float
    # Lighting and misc on non-working days, when only the lighting is on.
    lighting_kw: float
    pump_full_kw: float

    def to_json(self) -> str:
        return json.dumps(asdict(self))

    @classmethod
    def from_json(cls, text: str) -> "RuleReferences":
        return cls(**json.loads(text))


@dataclass(frozen=True)
class WasteEventDraft:
    rule_code: str
    # None for rules about both furnaces, or about the sand plant and fettling together.
    channel: str | None
    start_ts: int
    detected_ts: int
    end_ts: int | None
    kwh_per_day: float
    inr_per_day: float
    confidence: Confidence
    evidence: dict[str, float]


@dataclass(frozen=True)
class _Minutes:
    ts: IntArray
    kw: FloatArray


def learn_references(
    conn: Connection, plant: PlantConfig, first_day: int = 1, last_day: int = 28
) -> RuleReferences:
    """Learn each rule's reference from days first_day to last_day."""
    start, end = day_start_ts(first_day), day_start_ts(last_day + 1)
    calendar = _Calendar(plant)
    heats = _heats(conn, start, end)
    furnaces = _furnace_minutes(conn, plant, start, end)
    holding_kw = np.concatenate([_holding_kw(furnaces, h) for h in heats] or [np.zeros(0)])

    motor_levels = {}
    for code in ("SAND", "FETT"):
        motor = _minutes(conn, code, start, end)
        running = calendar.working(motor.ts) & (motor.kw > plant.waste_rules.motor_running_kw[code])
        motor_levels[code] = _two_levels(motor.kw[running], f"{code} running power")

    air = _minutes(conn, "AIR", start, end)
    air_running = air.kw > plant.waste_rules.air_running_kw
    production = calendar.working(air.ts) & ~calendar.in_break(air.ts) & air_running
    no_demand = (calendar.in_break(air.ts) | ~calendar.working(air.ts)) & air_running
    working_days = calendar.working_day_count(air.ts)

    misc = _minutes(conn, "MISC", start, end)
    night = calendar.working(misc.ts) & _between(misc.ts, NIGHT_START_MIN, NIGHT_END_MIN)
    pump = _minutes(conn, "PUMP", start, end)
    return RuleReferences(
        best_quartile_hold_min=float(np.percentile([h.hold_min for h in heats], 25)),
        lid_closed_holding_kw=_two_levels(holding_kw, "furnace holding power")[0],
        no_load_kw={code: levels[0] for code, levels in motor_levels.items()},
        loaded_kw={code: levels[1] for code, levels in motor_levels.items()},
        compressor_loaded_kw=_median(air.kw[production], "compressor power in production"),
        compressor_idle_kw=_median(air.kw[no_demand], "compressor power with no air used"),
        compressor_hours_per_working_day=int(production.sum()) / 60 / max(working_days, 1),
        lighting_night_kw=_median(misc.kw[night], "lighting at night"),
        lighting_kw=_median(misc.kw[~calendar.working(misc.ts)], "lighting on non-working days"),
        pump_full_kw=_median(pump.kw, "cooling pump power"),
    )


def evaluate_rules(
    conn: Connection,
    refs: RuleReferences | None,
    plant: PlantConfig,
    tariff: TariffConfig,
    start_ts: int,
    end_ts: int,
) -> list[WasteEventDraft]:
    """Waste found in the window [start_ts, end_ts), using only data recorded before end_ts.

    Without references (the learning phase) only the basic alarms run.
    """
    calendar = _Calendar(plant)
    prices = _Prices(tariff)
    drafts = _basic_alarms(conn, refs, plant, calendar, prices, start_ts, end_ts)
    drafts += _power_rules(conn, plant, prices, start_ts, end_ts)
    if refs is None:
        return drafts

    # Each key is a rule and channel that was evaluated: a draft if its condition holds, or
    # None if it does not (which closes the open event).
    findings: dict[tuple[str, str | None], WasteEventDraft | None] = {}
    leak = _air_leak(conn, refs, plant, calendar, prices, end_ts)
    if not isinstance(leak, _NotEvaluated):
        findings["W-AIR-LEAK", "AIR"] = leak
    if day_start_ts(day_index(end_ts)) == end_ts:
        findings.update(_daily_rules(conn, refs, plant, calendar, prices, end_ts))

    for (rule_code, channel_code), finding in findings.items():
        if finding is not None:
            drafts.append(finding)
            continue
        closing = _close_open_event(conn, rule_code, channel_code, end_ts)
        if closing is not None:
            drafts.append(closing)
    return drafts


def store_events(conn: Connection, drafts: list[WasteEventDraft]) -> list[int]:
    """Save drafts as waste events; a draft extends the open event of its rule and channel."""
    channel_ids = {code: id_ for code, id_ in conn.execute(select(channel.c.code, channel.c.id))}
    ids = []
    for draft in drafts:
        channel_id = None if draft.channel is None else channel_ids[draft.channel]
        same_channel = (
            waste_event.c.channel_id.is_(None)
            if channel_id is None
            else waste_event.c.channel_id == channel_id
        )
        open_id = conn.execute(
            select(waste_event.c.id)
            .where(
                waste_event.c.rule_code == draft.rule_code,
                same_channel,
                waste_event.c.end_ts.is_(None),
            )
            .order_by(waste_event.c.id.desc())
            .limit(1)
        ).scalar_one_or_none()
        latest = {
            "end_ts": draft.end_ts,
            "kwh_per_day": draft.kwh_per_day,
            "inr_per_day": draft.inr_per_day,
            "confidence": draft.confidence,
            "evidence_json": json.dumps(draft.evidence),
        }
        if open_id is not None:
            conn.execute(update(waste_event).where(waste_event.c.id == open_id).values(**latest))
            ids.append(open_id)
            continue
        result = conn.execute(
            insert(waste_event).values(
                rule_code=draft.rule_code,
                channel_id=channel_id,
                start_ts=draft.start_ts,
                detected_ts=draft.detected_ts,
                **latest,
            )
        )
        new_key = result.inserted_primary_key
        if new_key is None:
            raise RuntimeError("the database did not return the id of the new waste event")
        ids.append(int(new_key[0]))
    return ids


class _NotEvaluated:
    """Marks a rule that had too little data to decide, so its open event stays as it is."""


_NOT_EVALUATED = _NotEvaluated()


class _Calendar:
    """Working days and breaks for arrays of minute timestamps."""

    def __init__(self, plant: PlantConfig) -> None:
        self._breaks = [
            (minutes_since_midnight(b.start), minutes_since_midnight(b.start) + b.minutes)
            for b in plant.breaks
        ]
        self.break_hours_per_day = sum(b.minutes for b in plant.breaks) / 60

    def working(self, ts: IntArray) -> BoolArray:
        days = day_indices(ts)
        working_days = [day for day in np.unique(days).tolist() if is_working_day(day)]
        return np.isin(days, working_days)

    def in_break(self, ts: IntArray) -> BoolArray:
        minute = minutes_of_day(ts)
        mask = np.zeros(len(ts), dtype=bool)
        for start, end in self._breaks:
            mask |= (minute >= start) & (minute < end)
        return mask

    def working_day_count(self, ts: IntArray) -> int:
        return len(np.unique(day_indices(ts[self.working(ts)])))


class _Prices:
    """Tariff price and slot for arrays of minute timestamps."""

    def __init__(self, tariff: TariffConfig) -> None:
        self._price = np.zeros(24 * 60)
        self._peak = np.zeros(24 * 60, dtype=bool)
        for segment in day_segments(tariff):
            minutes = slice(segment.start_minute, segment.end_minute)
            self._price[minutes] = price_inr_per_kwh(segment.slot, tariff)
            self._peak[minutes] = segment.slot is TariffSlot.PEAK
        self.peak_premium = price_inr_per_kwh(TariffSlot.PEAK, tariff) - price_inr_per_kwh(
            TariffSlot.SOLAR, tariff
        )

    def price(self, ts: IntArray) -> FloatArray:
        return self._price[minutes_of_day(ts)]

    def peak(self, ts: IntArray) -> BoolArray:
        return self._peak[minutes_of_day(ts)]

    def mean_price(self, ts: IntArray) -> float:
        return float(self.price(ts).mean()) if len(ts) else 0.0


def _basic_alarms(
    conn: Connection,
    refs: RuleReferences | None,
    plant: PlantConfig,
    calendar: _Calendar,
    prices: _Prices,
    start_ts: int,
    end_ts: int,
) -> list[WasteEventDraft]:
    # Looking back by the longest alarm time finds a run that began in the previous window,
    # and closes one that ended exactly where this window starts.
    lookback_start = start_ts - AIR_BREAK_MIN * MINUTE
    drafts = []

    air = _minutes(conn, "AIR", lookback_start, end_ts)
    off_duty = calendar.in_break(air.ts) | ~calendar.working(air.ts)
    air_mask = off_duty & (air.kw > plant.waste_rules.air_running_kw)
    for run in _runs(air.ts, air_mask, AIR_BREAK_MIN, start_ts):
        # A break run wastes its power for the day's break hours; a non-working day all day.
        working = is_working_day(day_index(run[0]))
        hours = calendar.break_hours_per_day if working else 24.0
        drafts.append(
            _alarm_draft("W-AIR-BREAK", "AIR", air, run, AIR_BREAK_MIN, hours, end_ts, prices)
        )

    for code in ("SAND", "FETT"):
        motor = _minutes(conn, code, lookback_start, end_ts)
        threshold = (
            plant.waste_rules.motor_running_kw[code] if refs is None else refs.no_load_kw[code] / 2
        )
        mask = ~calendar.working(motor.ts) & (motor.kw > threshold)
        for run in _runs(motor.ts, mask, IDLE_MIN, start_ts):
            drafts.append(_alarm_draft("W-IDLE", code, motor, run, IDLE_MIN, 24.0, end_ts, prices))
    return drafts


def _alarm_draft(
    rule_code: str,
    code: str,
    minutes: _Minutes,
    run: tuple[int, int],
    alarm_min: int,
    hours_per_day: float,
    end_ts: int,
    prices: _Prices,
) -> WasteEventDraft:
    run_start, run_end = run
    in_run = (minutes.ts >= run_start) & (minutes.ts < run_end)
    kw = float(minutes.kw[in_run].mean())
    run_minutes = int(in_run.sum())
    kwh_per_day = kw * hours_per_day
    return WasteEventDraft(
        rule_code=rule_code,
        channel=code,
        start_ts=run_start,
        detected_ts=run_start + alarm_min * MINUTE,
        # A run that lasts to the end of the data may still be going on.
        end_ts=run_end if run_end < end_ts else None,
        kwh_per_day=kwh_per_day,
        inr_per_day=kwh_per_day * prices.mean_price(minutes.ts[in_run]),
        confidence="high",
        evidence={"kw": kw, "minutes": run_minutes, "kwh": kw * run_minutes / 60},
    )


def _air_leak(
    conn: Connection,
    refs: RuleReferences,
    plant: PlantConfig,
    calendar: _Calendar,
    prices: _Prices,
    end_ts: int,
) -> WasteEventDraft | None | _NotEvaluated:
    """Leak share from the compressor's power in the production minutes of the last hour.

    With no air used, the compressor draws its unloaded power plus the leaks; the learning
    phase gives that level, so the air demand of production is the loaded power minus the
    leaks. Any later rise in production power, such as a ruptured hose, is extra leakage.
    """
    settings = plant.waste_rules
    air = _minutes(conn, "AIR", end_ts - LEAK_LOOKBACK_MIN * MINUTE, end_ts)
    production = (
        calendar.working(air.ts) & ~calendar.in_break(air.ts) & (air.kw > settings.air_running_kw)
    )
    if production.sum() < LEAK_MIN_PRODUCTION_MIN:
        return _NOT_EVALUATED
    learned_leak_kw = refs.compressor_idle_kw - settings.compressor_unloaded_kw
    demand_kw = refs.compressor_loaded_kw - learned_leak_kw
    production_kw = float(np.median(air.kw[production]))
    leak_kw = production_kw - demand_kw
    share = leak_kw / demand_kw
    if share <= LEAK_SHARE_LIMIT:
        return None
    waste_kw = leak_kw - settings.achievable_leak_share * demand_kw
    kwh_per_day = waste_kw * refs.compressor_hours_per_working_day
    return WasteEventDraft(
        rule_code="W-AIR-LEAK",
        channel="AIR",
        start_ts=int(air.ts[production][0]),
        detected_ts=end_ts,
        end_ts=None,
        kwh_per_day=kwh_per_day,
        inr_per_day=kwh_per_day * prices.mean_price(air.ts[production]),
        # The leak is inferred from the compressor's nameplate unloaded power.
        confidence="medium",
        evidence={
            "leak_kw": leak_kw,
            "leak_share": share,
            "production_kw": production_kw,
            "demand_kw": demand_kw,
        },
    )


@dataclass(frozen=True)
class _IncomerPower:
    ts: IntArray
    kw: FloatArray
    kvar: FloatArray


def _power_rules(
    conn: Connection, plant: PlantConfig, prices: _Prices, start_ts: int, end_ts: int
) -> list[WasteEventDraft]:
    """W-KVA warnings for the window's 15-minute blocks, and W-PF for the last loaded hour."""
    drafts = _demand_warnings(conn, plant, start_ts, end_ts)
    low_power_factor = _low_power_factor(conn, plant, prices, end_ts)
    if isinstance(low_power_factor, WasteEventDraft):
        drafts.append(low_power_factor)
    elif low_power_factor is None:
        closing = _close_open_event(conn, "W-PF", "INC", end_ts)
        if closing is not None:
            drafts.append(closing)
    return drafts


def _low_power_factor(
    conn: Connection, plant: PlantConfig, prices: _Prices, end_ts: int
) -> WasteEventDraft | None | _NotEvaluated:
    """W-PF: the incomer's power factor over the loaded minutes of the last hour is too low.

    Nothing is wasted in kWh, so the event's saving is in rupees: the extra kVAh that a kVAh
    tariff bills for the last day's energy, compared with the APFC panel's target.
    """
    settings = plant.power
    incomer = _incomer_power(conn, end_ts - PF_LOOKBACK_MIN * MINUTE, end_ts)
    loaded = incomer.kw > PF_LOADED_KW
    if int(loaded.sum()) < PF_MIN_LOADED_MIN:
        return _NOT_EVALUATED
    pf = power_factor(float(incomer.kw[loaded].sum()), float(incomer.kvar[loaded].sum()))
    if pf >= settings.alert_power_factor:
        return None
    day_kwh = float(_minutes(conn, "INC", end_ts - DAY_SECONDS, end_ts).kw.sum()) / 60
    extra_kvah = day_kwh * (1 / pf - 1 / settings.apfc_target_power_factor)
    return WasteEventDraft(
        rule_code="W-PF",
        channel="INC",
        start_ts=int(incomer.ts[loaded][0]),
        detected_ts=end_ts,
        end_ts=None,
        kwh_per_day=0.0,
        inr_per_day=extra_kvah * prices.mean_price(incomer.ts[loaded]),
        confidence="high",
        evidence={
            "power_factor": pf,
            "target_power_factor": settings.apfc_target_power_factor,
            "extra_kvah_per_day": extra_kvah,
            "loaded_minutes": int(loaded.sum()),
        },
    )


def _demand_warnings(
    conn: Connection, plant: PlantConfig, start_ts: int, end_ts: int
) -> list[WasteEventDraft]:
    """W-KVA: a 15-minute block heading above the maximum demand target, found before it ends.

    From the block's fifth minute, the demand is projected as if the latest minute's load
    carried on to the end of the block. Fewer minutes give a projection that one short burst
    can swing. The warning also needs the present load to be above the target, because only
    then does cutting load now keep the block down.
    """
    settings = plant.power
    first_block = start_ts - start_ts % BLOCK_SECONDS
    incomer = _incomer_power(conn, first_block, end_ts)
    kva = np.hypot(incomer.kw, incomer.kvar)
    drafts = []
    for block_start in range(first_block, end_ts, BLOCK_SECONDS):
        in_block = (incomer.ts >= block_start) & (incomer.ts < block_start + BLOCK_SECONDS)
        block_ts, block_kva = incomer.ts[in_block], kva[in_block]
        for i in range(KVA_MIN_BLOCK_MIN - 1, len(block_kva)):
            projected = projected_block_kva(block_kva[: i + 1].tolist())
            if (
                projected <= settings.max_demand_target_kva
                or block_kva[i] <= settings.max_demand_target_kva
            ):
                continue
            block_end = block_start + BLOCK_SECONDS
            minute = int(np.flatnonzero(in_block)[i])
            drafts.append(
                WasteEventDraft(
                    rule_code="W-KVA",
                    channel="INC",
                    start_ts=block_start,
                    detected_ts=int(block_ts[i]) + MINUTE,
                    end_ts=block_end if block_end <= end_ts else None,
                    kwh_per_day=0.0,
                    inr_per_day=0.0,
                    confidence="high",
                    evidence={
                        "projected_kva": projected,
                        "target_kva": settings.max_demand_target_kva,
                        "kw": float(incomer.kw[minute]),
                        "kvar": float(incomer.kvar[minute]),
                        "extra_charge_inr": (projected - settings.max_demand_target_kva)
                        * settings.demand_charge_inr_per_kva_month,
                    },
                )
            )
            break
    return drafts


def _incomer_power(conn: Connection, start_ts: int, end_ts: int) -> _IncomerPower:
    """The incomer's minutes in [start_ts, end_ts) that report reactive power."""
    channel_id = select(channel.c.id).where(channel.c.code == "INC").scalar_subquery()
    rows = conn.execute(
        select(reading_1min.c.ts, reading_1min.c.kw, reading_1min.c.kvar)
        .where(
            reading_1min.c.channel_id == channel_id,
            reading_1min.c.ts >= start_ts,
            reading_1min.c.ts < end_ts,
            reading_1min.c.kvar.is_not(None),
        )
        .order_by(reading_1min.c.ts)
    ).all()
    return _IncomerPower(
        ts=np.array([row.ts for row in rows], dtype=np.int64),
        kw=np.array([row.kw for row in rows], dtype=np.float64),
        kvar=np.array([row.kvar for row in rows], dtype=np.float64),
    )


@dataclass(frozen=True)
class _Heat:
    furnace: str
    charge_t: float
    liquid_t: float
    start_ts: int
    melt_min: int
    hold_min: int
    tap_ts: int
    kwh: float


def _daily_rules(
    conn: Connection,
    refs: RuleReferences,
    plant: PlantConfig,
    calendar: _Calendar,
    prices: _Prices,
    end_ts: int,
) -> dict[tuple[str, str | None], WasteEventDraft | None]:
    start_ts = end_ts - LOOKBACK_DAYS * DAY_SECONDS
    misc = _minutes(conn, "MISC", start_ts, end_ts)
    working_days = calendar.working_day_count(misc.ts)
    if working_days == 0:
        return {}
    heats = _heats(conn, start_ts, end_ts)
    furnaces = _furnace_minutes(conn, plant, start_ts, end_ts)
    furnace_total = _furnace_total(furnaces, start_ts, end_ts)
    window = _Window(start_ts, end_ts, working_days)
    return {
        ("W-HOLD", None): _hold(heats, refs, plant, prices, window),
        ("W-LID", None): _lid(heats, furnaces, refs, prices, window),
        ("W-PART", None): _part(heats, plant, prices, window),
        ("W-PEAK", None): _peak(furnace_total, calendar, prices, window),
        ("W-IDLE", None): _idle_running(conn, refs, calendar, prices, window),
        ("W-PUMP", "PUMP"): _pump(conn, furnace_total, refs, plant, calendar, prices, window),
        ("W-LIGHT", "MISC"): _light(misc, refs, plant, calendar, prices, window),
    }


@dataclass(frozen=True)
class _Window:
    start_ts: int
    end_ts: int
    working_days: int


def _chronic_draft(
    rule_code: str,
    channel_code: str | None,
    window: _Window,
    kwh: float,
    inr: float,
    confidence: Confidence,
    evidence: dict[str, float],
) -> WasteEventDraft:
    """A pattern found over the window, with its waste per working day."""
    return WasteEventDraft(
        rule_code=rule_code,
        channel=channel_code,
        start_ts=window.start_ts,
        detected_ts=window.end_ts,
        end_ts=None,
        kwh_per_day=kwh / window.working_days,
        inr_per_day=inr / window.working_days,
        confidence=confidence,
        evidence=evidence,
    )


def _hold(
    heats: list[_Heat],
    refs: RuleReferences,
    plant: PlantConfig,
    prices: _Prices,
    window: _Window,
) -> WasteEventDraft | None:
    """W-HOLD: holding longer than the best quarter of heats plus 5 minutes.

    The waste is the holding beyond the recommended target (action A3), at lid-closed power.
    """
    if not heats:
        return None
    hold = np.array([h.hold_min for h in heats], dtype=float)
    limit = refs.best_quartile_hold_min + HOLD_MARGIN_MIN
    share_above = float((hold > limit).mean())
    if share_above < HEAT_SHARE_LIMIT:
        return None
    target = plant.waste_rules.hold_target_min
    excess_kwh = np.clip(hold - target, 0, None) * refs.lid_closed_holding_kw / 60
    tap_prices = prices.price(np.array([h.tap_ts for h in heats]))
    return _chronic_draft(
        "W-HOLD",
        None,
        window,
        float(excess_kwh.sum()),
        float((excess_kwh * tap_prices).sum()),
        "high",
        {
            "heats": len(heats),
            "share_above_limit": share_above,
            "mean_hold_min": float(hold.mean()),
            "limit_min": limit,
            "target_min": target,
        },
    )


def _lid(
    heats: list[_Heat],
    furnaces: dict[str, _Minutes],
    refs: RuleReferences,
    prices: _Prices,
    window: _Window,
) -> WasteEventDraft | None:
    """W-LID: holding power more than 30 kW above the lid-closed level for over 5 minutes."""
    if not heats:
        return None
    lid_minutes, excess_kwh = [], []
    for h in heats:
        holding_kw = _holding_kw(furnaces, h)
        lid_kw = holding_kw[holding_kw > refs.lid_closed_holding_kw + LID_EXTRA_KW]
        lid_minutes.append(len(lid_kw))
        # The first few minutes with the lid open are needed to sample and correct the melt.
        excess_min = max(0, len(lid_kw) - LID_MIN)
        extra_kw = float((lid_kw - refs.lid_closed_holding_kw).mean()) if len(lid_kw) else 0.0
        excess_kwh.append(excess_min * extra_kw / 60)
    share_above = float((np.array(lid_minutes) > LID_MIN).mean())
    if share_above < HEAT_SHARE_LIMIT:
        return None
    tap_prices = prices.price(np.array([h.tap_ts for h in heats]))
    return _chronic_draft(
        "W-LID",
        None,
        window,
        float(sum(excess_kwh)),
        float((np.array(excess_kwh) * tap_prices).sum()),
        "high",
        {
            "heats": len(heats),
            "share_above_limit": share_above,
            "mean_lid_open_min": float(np.mean(lid_minutes)),
        },
    )


def _part(
    heats: list[_Heat],
    plant: PlantConfig,
    prices: _Prices,
    window: _Window,
) -> WasteEventDraft | None:
    """W-PART: heats charged below 95% of the crucible.

    The waste (action A5) is the holding energy of the heats that fuller charges would avoid,
    and the melting energy that clean, dry, sized scrap saves. The meters cannot show whether
    clean scrap is already used, so the event stays open while charges stay partial.
    """
    if not heats:
        return None
    capacity_t = min(f.capacity_t for f in plant.furnaces)
    rated_kw = {f.code: f.rated_kw for f in plant.furnaces}
    share_partial = float(np.mean([h.charge_t < PART_CHARGE_SHARE * capacity_t for h in heats]))
    by_day: dict[int, list[_Heat]] = {}
    for h in heats:
        by_day.setdefault(day_index(h.start_ts), []).append(h)
    full_charge_t = plant.waste_rules.full_charge_t
    extra_heats = sum(
        max(0, len(day_heats) - math.ceil(sum(h.liquid_t for h in day_heats) / full_charge_t))
        for day_heats in by_day.values()
    )
    if share_partial < HEAT_SHARE_LIMIT:
        return None
    melt_kwh = np.array([h.melt_min * rated_kw[h.furnace] / 60 for h in heats])
    holding_kwh = np.array([h.kwh for h in heats]) - melt_kwh
    kwh = extra_heats * float(holding_kwh.mean()) + (
        plant.waste_rules.clean_scrap_melt_saving * float(melt_kwh.sum())
    )
    return _chronic_draft(
        "W-PART",
        None,
        window,
        kwh,
        kwh * prices.mean_price(np.array([h.tap_ts for h in heats])),
        # The clean-scrap saving is an assumption of action A5, not a measurement.
        "medium",
        {
            "heats": len(heats),
            "share_partial": share_partial,
            "extra_heats": extra_heats,
            "mean_charge_t": float(np.mean([h.charge_t for h in heats])),
        },
    )


def _peak(
    furnace_total: _Minutes, calendar: _Calendar, prices: _Prices, window: _Window
) -> WasteEventDraft | None:
    """W-PEAK: over 15% of the furnaces' energy on working days used in peak hours."""
    working = calendar.working(furnace_total.ts)
    total_kwh = float(furnace_total.kw[working].sum()) / 60
    peak_kwh = float(furnace_total.kw[working & prices.peak(furnace_total.ts)].sum()) / 60
    if total_kwh <= 0 or peak_kwh / total_kwh <= PEAK_SHARE_LIMIT:
        return None
    # Moving melting from peak to solar hours saves the price difference, not energy.
    return _chronic_draft(
        "W-PEAK",
        None,
        window,
        peak_kwh,
        peak_kwh * prices.peak_premium,
        "high",
        {"peak_share": peak_kwh / total_kwh, "peak_kwh": peak_kwh},
    )


def _idle_running(
    conn: Connection,
    refs: RuleReferences,
    calendar: _Calendar,
    prices: _Prices,
    window: _Window,
) -> WasteEventDraft | None:
    """W-IDLE pattern: motors left idling for over 10 minutes between loads on working days.

    The waste (action A7) is the power after the first 10 idle minutes of each stretch.
    """
    kwh = inr = 0.0
    evidence = {}
    for code in ("SAND", "FETT"):
        motor = _minutes(conn, code, window.start_ts, window.end_ts)
        no_load, loaded = refs.no_load_kw[code], refs.loaded_kw[code]
        idle = (
            calendar.working(motor.ts)
            & (motor.kw > no_load / 2)
            & (motor.kw < (no_load + loaded) / 2)
        )
        wasted = np.zeros(len(motor.ts), dtype=bool)
        for run_start, run_end in _runs(motor.ts, idle, IDLE_MIN + 1, window.start_ts):
            wasted |= (motor.ts >= run_start + IDLE_MIN * MINUTE) & (motor.ts < run_end)
        motor_kwh = float(motor.kw[wasted].sum()) / 60
        kwh += motor_kwh
        inr += float((motor.kw[wasted] * prices.price(motor.ts[wasted])).sum()) / 60
        evidence[f"{code.lower()}_kwh_per_day"] = motor_kwh / window.working_days
    if kwh <= 0:
        return None
    return _chronic_draft("W-IDLE", None, window, kwh, inr, "high", evidence)


def _pump(
    conn: Connection,
    furnace_total: _Minutes,
    refs: RuleReferences,
    plant: PlantConfig,
    calendar: _Calendar,
    prices: _Prices,
    window: _Window,
) -> WasteEventDraft | None:
    """W-PUMP: cooling pumps at full power while both furnaces have been off for over an hour.

    The waste (action A8) is half the pump power once both furnaces have been off for the
    standby time in plant.yaml, when one of the two pumps can stop.
    """
    pump = _minutes(conn, "PUMP", window.start_ts, window.end_ts)
    if not np.array_equal(pump.ts, furnace_total.ts):
        raise ValueError("the pump and furnace readings do not cover the same minutes")
    off_for = _minutes_off(furnace_total.kw)
    full_power = pump.kw >= 0.9 * refs.pump_full_kw
    if not np.any(full_power & (off_for > PUMP_OFF_MIN)):
        return None
    saving = (
        calendar.working(pump.ts)
        & full_power
        & (off_for > plant.waste_rules.pump_standby_after_min)
    )
    saved_kw = pump.kw[saving] / 2
    return _chronic_draft(
        "W-PUMP",
        "PUMP",
        window,
        float(saved_kw.sum()) / 60,
        float((saved_kw * prices.price(pump.ts[saving])).sum()) / 60,
        # The saving depends on the standby time that action A8 would use.
        "medium",
        {"full_power_kw": refs.pump_full_kw, "standby_minutes": float(saving.sum())},
    )


def _light(
    misc: _Minutes,
    refs: RuleReferences,
    plant: PlantConfig,
    calendar: _Calendar,
    prices: _Prices,
    window: _Window,
) -> WasteEventDraft | None:
    """W-LIGHT: lighting and misc load in daylight above 80% of its night level.

    The waste (action A9) is the switchable share of the lighting over the daylight hours.
    """
    settings = plant.waste_rules
    day_start = minutes_since_midnight(settings.daylight_start)
    day_end = minutes_since_midnight(settings.daylight_end)
    working = calendar.working(misc.ts)
    daylight = working & _between(misc.ts, day_start, day_end)
    night = working & _between(misc.ts, NIGHT_START_MIN, NIGHT_END_MIN)
    if not daylight.any() or not night.any():
        return None
    daylight_kw, night_kw = float(np.median(misc.kw[daylight])), float(np.median(misc.kw[night]))
    if daylight_kw <= LIGHT_DAY_TO_NIGHT * night_kw:
        return None
    kwh_per_day = refs.lighting_kw * settings.switchable_lighting_share * (day_end - day_start) / 60
    kwh = kwh_per_day * window.working_days
    return _chronic_draft(
        "W-LIGHT",
        "MISC",
        window,
        kwh,
        kwh * prices.mean_price(misc.ts[daylight]),
        # The saving assumes the switchable share of the lighting in plant.yaml.
        "medium",
        {"daylight_kw": daylight_kw, "night_kw": night_kw, "lighting_kw": refs.lighting_kw},
    )


def _close_open_event(
    conn: Connection, rule_code: str, channel_code: str | None, end_ts: int
) -> WasteEventDraft | None:
    """A draft that closes the open event of this rule and channel, keeping its figures."""
    channel_filter = (
        waste_event.c.channel_id.is_(None)
        if channel_code is None
        else waste_event.c.channel_id
        == select(channel.c.id).where(channel.c.code == channel_code).scalar_subquery()
    )
    row = (
        conn.execute(
            select(waste_event).where(
                waste_event.c.rule_code == rule_code, channel_filter, waste_event.c.end_ts.is_(None)
            )
        )
        .mappings()
        .first()
    )
    if row is None:
        return None
    return WasteEventDraft(
        rule_code=rule_code,
        channel=channel_code,
        start_ts=row["start_ts"],
        detected_ts=row["detected_ts"],
        end_ts=end_ts,
        kwh_per_day=row["kwh_per_day"],
        inr_per_day=row["inr_per_day"],
        confidence=row["confidence"],
        evidence=json.loads(row["evidence_json"]),
    )


def _minutes(conn: Connection, code: str, start_ts: int, end_ts: int) -> _Minutes:
    channel_id = select(channel.c.id).where(channel.c.code == code).scalar_subquery()
    rows = conn.execute(
        select(reading_1min.c.ts, reading_1min.c.kw)
        .where(
            reading_1min.c.channel_id == channel_id,
            reading_1min.c.ts >= start_ts,
            reading_1min.c.ts < end_ts,
        )
        .order_by(reading_1min.c.ts)
    ).all()
    return _Minutes(
        ts=np.array([row.ts for row in rows], dtype=np.int64),
        kw=np.array([row.kw for row in rows], dtype=np.float64),
    )


def _heats(conn: Connection, start_ts: int, end_ts: int) -> list[_Heat]:
    rows = conn.execute(
        select(heat)
        .where(heat.c.tap_ts >= start_ts, heat.c.tap_ts < end_ts)
        .order_by(heat.c.tap_ts)
    ).mappings()
    return [
        _Heat(
            furnace=row["furnace_code"],
            charge_t=row["charge_t"],
            liquid_t=row["liquid_t"],
            start_ts=row["start_ts"],
            melt_min=row["melt_min"],
            hold_min=row["hold_min"],
            tap_ts=row["tap_ts"],
            kwh=row["kwh"],
        )
        for row in rows
    ]


def _furnace_minutes(
    conn: Connection, plant: PlantConfig, start_ts: int, end_ts: int
) -> dict[str, _Minutes]:
    """Each furnace's power, from early enough to cover every heat tapped in the period."""
    return {
        f.code: _minutes(conn, f.code, start_ts - HEAT_MAX_SECONDS, end_ts) for f in plant.furnaces
    }


def _holding_kw(furnaces: dict[str, _Minutes], h: _Heat) -> FloatArray:
    """The heat's furnace power from the end of melting to tapping."""
    minutes = furnaces[h.furnace]
    first = int(np.searchsorted(minutes.ts, h.start_ts + h.melt_min * MINUTE))
    last = int(np.searchsorted(minutes.ts, h.tap_ts))
    return minutes.kw[first:last]


def _furnace_total(furnaces: dict[str, _Minutes], start_ts: int, end_ts: int) -> _Minutes:
    """All furnaces' power added up, minute by minute, in [start_ts, end_ts)."""
    parts = []
    for minutes in furnaces.values():
        in_period = (minutes.ts >= start_ts) & (minutes.ts < end_ts)
        parts.append(_Minutes(minutes.ts[in_period], minutes.kw[in_period]))
    if any(not np.array_equal(part.ts, parts[0].ts) for part in parts):
        raise ValueError("the furnace readings do not cover the same minutes")
    return _Minutes(parts[0].ts, np.sum([part.kw for part in parts], axis=0))


def _minutes_off(kw: FloatArray) -> FloatArray:
    """For each minute, how many minutes the load has been off (0 while it is on)."""
    off_for = np.zeros(len(kw))
    count = 0.0
    for i, value in enumerate(kw.tolist()):
        count = count + 1 if value < OFF_KW else 0.0
        off_for[i] = count
    return off_for


def _runs(
    ts: IntArray, mask: BoolArray, min_minutes: int, not_ended_before: int
) -> list[tuple[int, int]]:
    """(start, end) of each stretch of at least min_minutes consecutive minutes where mask holds.

    `end` is exclusive. Stretches that ended before `not_ended_before` are left out: an earlier
    window has already reported them.
    """
    marked = ts[mask]
    if marked.size == 0:
        return []
    splits = np.flatnonzero(np.diff(marked) != MINUTE) + 1
    runs = []
    for part in np.split(marked, splits):
        run_start, run_end = int(part[0]), int(part[-1]) + MINUTE
        if run_end - run_start >= min_minutes * MINUTE and run_end >= not_ended_before:
            runs.append((run_start, run_end))
    return runs


def _between(ts: IntArray, start_minute: int, end_minute: int) -> BoolArray:
    """Minutes of the day in [start_minute, end_minute), which may wrap past midnight."""
    minute = minutes_of_day(ts)
    if start_minute <= end_minute:
        return np.asarray((minute >= start_minute) & (minute < end_minute))
    return np.asarray((minute >= start_minute) | (minute < end_minute))


def _two_levels(values: FloatArray, what: str) -> tuple[float, float]:
    """The low and high levels of a load that switches between two power levels."""
    if len(values) < 2:
        raise ValueError(f"cannot learn the {what}: too few readings")
    ordered = np.sort(values)
    split = int(np.argmax(np.diff(ordered))) + 1
    return float(np.median(ordered[:split])), float(np.median(ordered[split:]))


def _median(values: FloatArray, what: str) -> float:
    if len(values) == 0:
        raise ValueError(f"cannot learn the {what}: no readings")
    return float(np.median(values))
