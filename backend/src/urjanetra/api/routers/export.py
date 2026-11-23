"""CSV exports of the reports (PRD.md F17), for a spreadsheet or an auditor."""

import csv
import datetime as dt
import io
from collections.abc import Iterable, Sequence
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from fastapi.responses import Response

from urjanetra.analytics.carbon import carbon_days, heat_carbon
from urjanetra.api.deps import Context
from urjanetra.api.errors import ERROR_RESPONSES
from urjanetra.api.routers.carbon import story_day_range
from urjanetra.api.routers.mv import verified_days
from urjanetra.domain.time import day_date
from urjanetra.runtime.clock import SimClock

router = APIRouter(prefix="/api/export", tags=["export"], responses=ERROR_RESPONSES)

SAVINGS_COLUMNS = (
    "date",
    "state",
    "counted",
    "adjusted_baseline_kwh",
    "actual_kwh",
    "avoided_kwh",
    "energy_saving_inr",
    "tod_saving_inr",
    "kg_co2_avoided",
)
CARBON_COLUMNS = ("date", "kwh", "liquid_t", "scope2_kg", "kg_co2_per_t")
HEAT_CARBON_COLUMNS = (
    "heat_id",
    "date",
    "furnace",
    "alloy",
    "liquid_t",
    "good_castings_t",
    "melting_kwh",
    "shared_kwh",
    "scope2_kg",
)


@router.get(
    "/{report}.csv",
    response_class=Response,
    responses={200: {"content": {"text/csv": {}}, "description": "The report as CSV"}},
)
def export_csv(
    report: Literal["savings", "carbon", "heat-carbon"],
    ctx: Context,
    from_date: Annotated[dt.date | None, Query(alias="from")] = None,
    to_date: Annotated[dt.date | None, Query(alias="to")] = None,
    as_of: int | None = None,
) -> Response:
    """One row per day (per heat for heat-carbon), cut at the sim clock (or `as_of`).

    Without a period, the whole story.
    """
    from_day, to_day = story_day_range(
        ctx.scenario.days,
        from_date or day_date(1),
        to_date or day_date(ctx.scenario.days),
    )
    first, last = day_date(from_day), day_date(to_day)
    now = as_of if as_of is not None else SimClock(ctx.conn).now()
    if report == "savings":
        rows: list[Sequence[object]] = [
            (
                day.date,
                day.state,
                day.counted,
                day.adjusted_baseline_kwh,
                day.actual_kwh,
                day.avoided_kwh,
                day.energy_saving_inr,
                day.tod_saving_inr,
                day.kg_co2_avoided,
            )
            for day in verified_days(ctx.conn, now)
            if first <= day.date <= last
        ]
        text = _csv(SAVINGS_COLUMNS, rows)
    elif report == "heat-carbon":
        text = _csv(
            HEAT_CARBON_COLUMNS,
            [
                (
                    row.heat_id,
                    row.date,
                    row.furnace,
                    row.alloy,
                    row.liquid_t,
                    row.good_t,
                    row.melting_kwh,
                    row.shared_kwh,
                    row.scope2_kg,
                )
                for row in heat_carbon(ctx.conn, ctx.plant, from_day, to_day, now)
            ],
        )
    else:
        text = _csv(
            CARBON_COLUMNS,
            [
                (day.date, day.kwh, day.liquid_t, day.scope2_kg, day.kg_per_t)
                for day in carbon_days(ctx.conn, ctx.plant, from_day, to_day, now)
            ],
        )
    filename = f"urjanetra-{report}-{first.isoformat()}-to-{last.isoformat()}.csv"
    return Response(
        content=text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _csv(columns: Sequence[str], rows: Iterable[Sequence[object]]) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(columns)
    writer.writerows([_cell(value) for value in row] for row in rows)
    return out.getvalue()


def _cell(value: object) -> object:
    # Three decimals are finer than any meter; a missing value is an empty cell.
    if isinstance(value, float):
        return round(value, 3)
    return "" if value is None else value
