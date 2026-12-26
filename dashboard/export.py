"""Write the data behind the web dashboard as one JSON file.

Run `python -m dashboard.export` before building the site. The analysis happens
here, in the volve package. The site slices these tables to the chosen dates and
adds up volumes and hours.

Dates are whole days since 1 January 1970, and months are whole months since
January 1970, so a series needs only its first date.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pandas as pd

from dashboard import style, text
from volve import data, events, field, pressure, states, wells

OUTPUT = Path(__file__).resolve().parents[1] / "site" / "src" / "volve.json"
# The site's page is a warm black, so its greys are warmer than the ones in style.py.
GREYS = {"stop_fill": "rgba(163, 160, 155, 0.14)", "reference": "#A3A09B"}
DECIMALS = {"hours": 5, "wi": 4, "water_cut": 3, "gor": 3, "vrr": 4, "cum_vrr": 4, "cum_oil": 6}
STATE_CODES = {"full": "f", "partial": "p"}


def day(date: pd.Timestamp) -> int:
    return (pd.Timestamp(date).normalize() - pd.Timestamp(0)).days


def month(date: pd.Timestamp | pd.Period) -> int:
    return (date.year - 1970) * 12 + date.month - 1


def column(values: pd.Series, decimals: int = 2) -> list:
    """Rounded values, with whole numbers written without a decimal point and gaps as null."""
    rounded = [None if pd.isna(v) else round(float(v), decimals) for v in values]
    return [int(v) if v is not None and v.is_integer() else v for v in rounded]


def columns(frame: pd.DataFrame, names: list[str]) -> dict[str, list]:
    return {name: column(frame[name], DECIMALS.get(name, 2)) for name in names}


def by_day(frame: pd.DataFrame, names: list[str]) -> dict:
    """A daily table on an unbroken calendar."""
    whole = frame.reindex(pd.date_range(frame.index.min(), frame.index.max(), freq="D"))
    return {"first": day(whole.index[0]), **columns(whole, names)}


def by_month(frame: pd.DataFrame, names: list[str]) -> dict:
    whole = frame.reindex(pd.date_range(frame.index.min(), frame.index.max(), freq="MS"))
    return {"first": month(whole.index[0]), **columns(whole, names)}


def day_spans(frame: pd.DataFrame) -> list[list[int]]:
    return [[day(row.start), day(row.end)] for row in frame.itertuples()]


def field_tables(days: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> dict:
    names = ["oil", "water", "gas", "wi", "water_cut", "gor", "vrr", "cum_vrr"]
    curve = field.well_rate_vs_cumulative(days)
    regimes = field.gor_regimes(days)
    return {
        "daily": by_day(field.field_series(days, monthly=False).loc[start:end], names),
        "monthly": by_month(field.field_series(days, monthly=True).loc[start.replace(day=1) : end], names),
        "stops": day_spans(field.field_stops(days, min_days=5)),
        "arrivals": {well: month(first) for well, first in field.water_arrival(days)["arrival"].items()},
        "half_water": month(field.water_cut_crossing(field.field_monthly(days), 50)),
        "shared_gor": [[month(r.start), month(r.end)] for r in regimes[regimes["common_ratio"]].itertuples()],
        "efficiency": {str(year): round(value, 4) for year, value in field.injection_efficiency(days).items()},
        "rate_against_cumulative": {
            well: {
                "month": [month(m) for m in rows["month"]],
                "cum_oil": column(rows["cum_oil"] / 1e6, 5),
                "rate": column(rows["oil_rate"], 2),
            }
            for well, rows in curve.groupby("well")
        },
    }


def well_tables(days: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> list[dict]:
    """One entry per well and role, in the order of wells.lives()."""
    failed = days[days["gauge"] == "failed"].groupby("well")["date"].min()
    rows = []
    for life, (label, _) in zip(wells.lives(days).itertuples(), wells.activity_rows(days)):
        producer = life.role == wells.PRODUCER
        volumes = ["oil", "water", "gas"] if producer else ["wi"]
        ratios = ["water_cut", "gor"] if producer else []
        first, last = max(life.start, start), min(life.end, end)
        daily = wells.well_series(days, life.well, life.role, monthly=False).loc[first:last]
        monthly = wells.well_series(days, life.well, life.role, monthly=True).loc[:end]
        mine = wells.well_days(days, life.well, life.role).loc[first:last]
        states_by_day = [
            STATE_CODES["full"] if state == "full" else STATE_CODES["partial"] if hours > 0 else "s"
            for state, hours in zip(mine["hours_state"], mine["hours"].fillna(0))
        ]
        rows.append(
            {
                "well": life.well,
                "role": life.role,
                "label": label,
                "start": day(life.start),
                "end": day(life.end),
                "daily": {**by_day(daily, ["hours", *volumes, *ratios]), "state": "".join(states_by_day)},
                "monthly": by_month(monthly, ["hours", "days", *volumes, *ratios, *(["cum_oil"] if producer else [])]),
                "stops": day_spans(wells.stops(days, life.well, life.role)),
                "events": [
                    {
                        "start": day(e.start),
                        "end": day(e.end),
                        "suspect": e.kind == events.SUSPECT_VOLUME,
                        "tag": e.tag,
                        "label": e.label,
                        "when": e.when,
                        "note": e.note,
                    }
                    for e in events.EVENTS
                    if e.well == life.well and producer
                ],
                "gauge_failed": day(failed[life.well]) if producer and life.well in failed else None,
            }
        )
    return rows


def pressure_tables(days: pd.DataFrame) -> dict:
    readings = pressure.shut_in_readings(days)
    periods = pressure.shut_in_periods(days, readings)
    return {
        "flowing": {
            well: {"day": [day(d) for d in rows["date"]], "dhp": column(rows["dhp"], 2)}
            for well, rows in pressure.flowing(days).groupby("well")
        },
        "shut_in": {
            well: {
                "day": [day(d) for d in rows["date"]],
                "dhp": column(rows["dhp"], 5),
                "stable": [int(s) for s in rows["stabilised"]],
            }
            for well, rows in readings.groupby("well")
        },
        "periods": [
            {
                "well": p.well,
                "start": day(p.start),
                "end": day(p.end),
                "readings": p.readings,
                "before": None if math.isnan(p.before) else round(p.before, 5),
                "last_day": p.last_day,
            }
            for p in periods.itertuples()
        ],
    }


def page_text(days: pd.DataFrame) -> dict:
    """The page text: fixed strings by name, then the captions that differ by resolution or by well."""
    fixed = {name.lower(): value for name, value in vars(text).items() if name.isupper() and isinstance(value, str)}
    by_resolution = {
        "field_production": text.field_production_plotted,
        "voidage": text.voidage_plotted,
        "phase": text.phase_plotted,
        "comparison_rate": text.comparison_rate_plotted,
        "comparison_cut": text.comparison_cut_plotted,
        "injection": text.injection_plotted,
    }
    return {
        **fixed,
        **{name: {"monthly": plotted(True), "daily": plotted(False)} for name, plotted in by_resolution.items()},
        "field_cards": text.FIELD_CARD_HELP,
        "well_cards": text.WELL_CARD_HELP,
        "well_production": {
            well: {
                "monthly": text.well_production_plotted(well, True, False, False),
                "daily": text.well_production_plotted(well, False, False, False),
            }
            for well in style.WELLS
        },
        "well_phase": {well: text.well_phase_plotted(well) for well in style.WELLS},
        "well_cut_cumulative": text.well_cut_cumulative_plotted(False),
        "no_gauge": {well: text.no_gauge(well) for well in style.WELLS},
        "outside": {
            label: text.well_outside_range(life.well, life.role, life.start, life.end)
            for life, (label, _) in zip(wells.lives(days).itertuples(), wells.activity_rows(days))
        },
    }


def tables(days: pd.DataFrame) -> dict:
    on_stream = days.loc[days["hours"] > 0, "date"]
    start, end = on_stream.min(), on_stream.max()
    return {
        "start": day(start),
        "end": day(end),
        "last_complete_month": month(field.rates.last_complete_month(days)),
        "colours": {name.lower(): value for name, value in vars(style).items() if name.isupper()} | GREYS,
        "field": field_tables(days, start, end),
        "wells": well_tables(days, start, end),
        "pressure": pressure_tables(days),
        "text": page_text(days),
    }


def main(output: Path = OUTPUT) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    built = tables(states.classify(data.load_daily()))
    output.write_text(json.dumps(built, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{output}: {output.stat().st_size / 1024:,.0f} KB")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:2]))
