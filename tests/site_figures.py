"""Figures the web dashboard adds up in the browser, computed here by the analysis package.

`python -m tests.site_figures` writes them to site/tests/expected.json. The site's
own tests compare its results with that file, and test_export.py checks that the
file still matches the package.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from dashboard import text
from dashboard.export import day, month
from volve import data, field, pressure, states, wells

OUTPUT = Path(__file__).resolve().parents[1] / "site" / "tests" / "expected.json"

RANGES = {
    "the whole record": ("2008-02-12", "2016-09-17"),
    "one year": ("2012-01-01", "2012-12-31"),
    "months cut short at both ends": ("2015-03-10", "2015-11-20"),
    "before injection started": ("2008-02-12", "2008-04-10"),
    "inside a field stop": ("2012-08-20", "2012-09-20"),
    "the change of role on F-5": ("2016-03-01", "2016-06-30"),
    "the last 17 days": ("2016-09-01", "2016-09-17"),
    "one day": ("2015-06-15", "2015-06-15"),
}


def plain(value):
    """A value JSON can hold, with a missing number as null."""
    if isinstance(value, (float, np.floating)):
        return round(float(value), 6) if np.isfinite(value) else None
    return int(value) if isinstance(value, np.integer) else value


def rows(frame: pd.DataFrame, names: dict[str, str]) -> list[dict]:
    return [{new: plain(row[old]) for old, new in names.items()} for _, row in frame.iterrows()]


def totals(days, start, end) -> dict:
    return {name: plain(value) for name, value in vars(field.totals(days, start, end)).items()}


def headline(days, start, end) -> dict:
    h = field.headline(days, start, end)
    return {
        "from": day(h.start),
        "to": day(h.end),
        "month": None if h.period is None else month(h.period),
        "oilRate": plain(h.oil_rate),
        "waterCut": plain(h.water_cut),
        "vrr": plain(h.vrr),
        "producers": h.producers,
        "injectors": h.injectors,
    }


def summaries(days, start, end) -> list[dict | None]:
    found = []
    for life in wells.lives(days).itertuples():
        s = wells.summary(days, life.well, life.role, start, end)
        totals = s and {name: plain(s[name]) for name in ("volume", "uptime", "rate")}
        found.append(s and {"from": day(s["start"]), "to": day(s["end"])} | totals)
    return found


def build_up_speeds(days, readings, periods, start, end) -> list[dict]:
    speed = pressure.build_up_speed(periods[periods["start"].between(start, end)], readings)
    if speed.empty:
        return []
    return [
        {
            "well": row.well,
            "periods": row.periods,
            "secondDay": plain(row.day_2_change),
            "thirdDay": plain(row.day_3_change),
            "longest": row.longest_days,
            "sentence": text.build_up_sentence(row.well, row.periods, row.day_2_change, row.day_3_change),
        }
        for row in speed.itertuples()
    ]


def same_day(readings, start, end) -> list[dict]:
    pairs = pressure.same_day(readings[readings["date"].between(start, end)])
    return [
        {
            "a": a,
            "b": b,
            "days": len(rows),
            "median": plain(rows["difference"].median()),
            "largest": plain(rows["difference"].abs().max()),
            "first": day(rows["date"].min()),
            "last": day(rows["date"].max()),
        }
        for (a, b), rows in pairs.groupby(["well_a", "well_b"])
    ]


def build(days: pd.DataFrame) -> dict:
    readings = pressure.shut_in_readings(days)
    periods = pressure.shut_in_periods(days, readings)
    expected = {}
    for name, dates in RANGES.items():
        start, end = map(pd.Timestamp, dates)
        rates = wells.rate_while_flowing(days, start, end)
        expected[name] = {
            "from": day(start),
            "to": day(end),
            "totals": totals(days, start, end),
            "headline": headline(days, start, end),
            "summaries": summaries(days, start, end),
            "rateByYear": rows(rates, {n: n for n in ("well", "year", "rate", "oil", "hours")}),
            "buildUpSpeed": build_up_speeds(days, readings, periods, start, end),
            "sameDay": same_day(readings, start, end),
        }
    return expected


if __name__ == "__main__":
    built = build(states.classify(data.load_daily()))
    OUTPUT.write_text(json.dumps(built, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
