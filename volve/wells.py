"""Per-well figures behind the Well Diagnostics and Well Comparison pages.

A well's life in a role runs from its first to its last day with volume in that
role: oil for a producer, injected water for an injector. F-5 has two lives, as
an injector to April 2016 and as a producer from then. Every figure here covers
the well's life in the chosen role only.

A day's volume is that day's rate in Sm³/d. A month's average rate is the
month's volume divided by the days of the month that fall inside the well's life,
so a well that started on the 20th is averaged over the days it existed.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from volve.field import MIN_LIQUID_FOR_RATIO

PRODUCER, INJECTOR = "producer", "injector"
ROLE_VOLUME = {PRODUCER: "oil", INJECTOR: "wi"}
MIN_STOP_DAYS = 5

ACTIVITY = (
    "producing all day",
    "producing part of the day",
    "injecting all day",
    "injecting part of the day",
    "shut in",
)


def _with_roles(days: pd.DataFrame) -> pd.DataFrame:
    """Days with each no-row day given the role of the well's previous row."""
    filled = days.sort_values(["well", "date"]).copy()
    filled["role"] = filled.groupby("well")["role"].ffill()
    filled["role"] = filled.groupby("well")["role"].bfill()
    return filled


def lives(days: pd.DataFrame) -> pd.DataFrame:
    """First and last day of each well's life in each role: producers first, then injectors, each by start date."""
    days = _with_roles(days)
    rows = []
    for (well, role), group in days.groupby(["well", "role"]):
        active = group[group[ROLE_VOLUME[role]] > 0]["date"]
        if active.empty:
            continue
        rows.append({"well": well, "role": role, "start": active.min(), "end": active.max()})
    found = pd.DataFrame(rows)
    rank = found["role"].map({PRODUCER: 0, INJECTOR: 1})
    return found.assign(rank=rank).sort_values(["rank", "start"]).drop(columns="rank").reset_index(drop=True)


def wells_by_role(days: pd.DataFrame) -> dict[str, list[str]]:
    """Producers and injectors, each in the order the wells started in that role."""
    found = lives(days)
    return {role: list(found.loc[found["role"] == role, "well"]) for role in (PRODUCER, INJECTOR)}


def well_days(days: pd.DataFrame, well: str, role: str) -> pd.DataFrame:
    """One entry per calendar day of the well's life in the role."""
    life = lives(days).set_index(["well", "role"]).loc[(well, role)]
    days = _with_roles(days)
    mine = days[(days["well"] == well) & days["date"].between(life["start"], life["end"])]
    return mine.set_index("date").sort_index()


def _ratios(frame: pd.DataFrame, daily: bool) -> pd.DataFrame:
    liquid = frame["oil"] + frame["water"]
    frame["liquid"] = liquid
    frame["water_cut"] = 100 * frame["water"] / liquid.where(liquid != 0)
    frame["gor"] = frame["gas"] / frame["oil"].where(frame["oil"] != 0)
    if daily:
        unusable = (liquid < MIN_LIQUID_FOR_RATIO) | (frame[["oil", "water", "gas"]] < 0).any(axis=1)
        frame.loc[unusable, ["water_cut", "gor"]] = np.nan
    return frame


def well_series(days: pd.DataFrame, well: str, role: str, monthly: bool) -> pd.DataFrame:
    """Rates in Sm³/d, ratios and hours on stream, by day or by month, over the well's life in the role.

    Producers get oil, water, gas, liquid, water cut, GOR and the well's cumulative
    oil (million Sm³) at the end of each period. Injectors get injected water.
    Daily ratios are left blank on days with under MIN_LIQUID_FOR_RATIO Sm³ of
    liquid or with a negative volume, as for the field.
    """
    mine = well_days(days, well, role)
    columns = ["oil", "water", "gas"] if role == PRODUCER else ["wi"]
    volumes = mine[columns].fillna(0)
    volumes["hours"] = mine["hours"].fillna(0)
    if monthly:
        month = volumes.index.to_period("M")
        series = volumes.groupby(month).sum()
        in_life = volumes.groupby(month).size()
        for column in columns:
            series[column] = series[column] / in_life
        series["days"] = in_life
        series.index = series.index.to_timestamp()
    else:
        series = volumes.copy()
    if role == PRODUCER:
        series = _ratios(series, daily=not monthly)
        cumulative = volumes["oil"].cumsum() / 1e6
        if monthly:
            series["cum_oil"] = cumulative.groupby(cumulative.index.to_period("M")).last().to_numpy()
        else:
            series["cum_oil"] = cumulative
    series.index.name = "date"
    return series


def stops(days: pd.DataFrame, well: str, role: str, min_days: int = MIN_STOP_DAYS) -> pd.DataFrame:
    """Runs of min_days or more days inside the well's life with no hours on stream."""
    mine = well_days(days, well, role)
    idle = mine["hours"].fillna(0) <= 0
    run = (idle != idle.shift()).cumsum()
    found = [
        {"start": span.index.min(), "end": span.index.max(), "days": len(span)}
        for _, span in idle[idle].groupby(run[idle])
        if len(span) >= min_days
    ]
    return pd.DataFrame(found, columns=["start", "end", "days"])


def _in_range(frame: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    return frame[frame["date"].between(start, end)]


def uptime(days: pd.DataFrame, role: str, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    """Hours on stream as a share of the hours in each well's life that fall inside the range."""
    rows = []
    for well in wells_by_role(days)[role]:
        mine = well_days(days, well, role).reset_index()
        mine = _in_range(mine, start, end)
        if mine.empty:
            continue
        hours = float(mine["hours"].fillna(0).sum())
        rows.append(
            {
                "well": well,
                "days": len(mine),
                "hours": hours,
                "uptime": 100 * hours / (24 * len(mine)),
                ROLE_VOLUME[role]: float(mine[ROLE_VOLUME[role]].fillna(0).sum()) / 1e6,
            }
        )
    return pd.DataFrame(rows)


def rate_while_flowing(days: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    """Each producer's oil per 24 hours on stream, by calendar year, from days with hours on stream."""
    rows = []
    for well in wells_by_role(days)[PRODUCER]:
        mine = _in_range(well_days(days, well, PRODUCER).reset_index(), start, end)
        flowing = mine[mine["hours"] > 0]
        for year, group in flowing.groupby(flowing["date"].dt.year):
            hours = group["hours"].sum()
            rows.append(
                {
                    "well": well,
                    "year": int(year),
                    "oil": float(group["oil"].sum()),
                    "hours": float(hours),
                    "rate": float(24 * group["oil"].sum() / hours),
                }
            )
    return pd.DataFrame(rows, columns=["well", "year", "oil", "hours", "rate"])


def activity_rows(days: pd.DataFrame) -> list[tuple[str, str]]:
    """(label, well) for each row of the activity chart, in the order of lives().

    A well with one life is labelled by its name; F-5, with two, gets a row for each role.
    """
    found = lives(days)
    twice = set(found.loc[found["well"].duplicated(), "well"])
    return [(_row_label(life.well, life.role, twice), life.well) for life in found.itertuples()]


def _row_label(well: str, role: str, twice: set[str]) -> str:
    if well not in twice:
        return well
    return f"{well} {'producing' if role == PRODUCER else 'injecting'}"


def activity(days: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    """What each well was doing on each day of its life in each role: one of ACTIVITY, by date and row."""
    found = lives(days)
    twice = set(found.loc[found["well"].duplicated(), "well"])
    frames = []
    for life in found.itertuples():
        mine = well_days(days, life.well, life.role).reset_index()
        mine = _in_range(mine, start, end)
        hours = mine["hours"].fillna(0)
        verb = "producing" if life.role == PRODUCER else "injecting"
        state = np.select(
            [mine["hours_state"] == "full", hours > 0],
            [f"{verb} all day", f"{verb} part of the day"],
            "shut in",
        )
        frames.append(
            pd.DataFrame(
                {
                    "date": mine["date"],
                    "well": life.well,
                    "role": life.role,
                    "row": _row_label(life.well, life.role, twice),
                    "state": state,
                }
            )
        )
    return pd.concat(frames, ignore_index=True)


def summary(days: pd.DataFrame, well: str, role: str, start: pd.Timestamp, end: pd.Timestamp) -> dict | None:
    """The well's life in the role inside the range: dates, volume, uptime and rate while on stream.

    Volume is oil for a producer and injected water for an injector, in million Sm³.
    The rate is that volume per 24 hours on stream, from days with hours on stream.
    """
    mine = _in_range(well_days(days, well, role).reset_index(), start, end)
    if mine.empty:
        return None
    column = ROLE_VOLUME[role]
    hours = mine["hours"].fillna(0)
    on = mine[hours > 0]
    return {
        "start": mine["date"].min(),
        "end": mine["date"].max(),
        "days": len(mine),
        "volume": float(mine[column].fillna(0).sum()) / 1e6,
        "uptime": 100 * float(hours.sum()) / (24 * len(mine)),
        "rate": 24 * float(on[column].sum()) / float(on["hours"].sum()) if len(on) else float("nan"),
    }
