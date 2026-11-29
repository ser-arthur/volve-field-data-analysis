"""Shut-in pressures: the file's only measurements close to reservoir pressure.

A producing well's downhole gauge reads below reservoir pressure by the drawdown
that drives the flow. With the well shut in, pressure builds back towards the
reservoir's. A shut-in reading is used when:

- the well was shut in for the whole day and its gauge was live;
- the gauge temperature is no more than COLD_MARGIN below the well's typical
  shut-in temperature. Fluid pumped into a well to kill it cools the gauge and
  raises the pressure above anything the reservoir supplies, so cold readings
  are left out.

A reading counts as stabilised when the previous day also qualifies and the
pressure moved by less than STABLE_CHANGE.

A shut-in period is a run of days inside a producer's life with no hours on
stream. Its readings are numbered from the first day shut in, and the last
flowing pressure before it is kept as the starting point of the build-up.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

COLD_MARGIN = 5.0
STABLE_CHANGE = 1.0


def shut_in_readings(days: pd.DataFrame) -> pd.DataFrame:
    shut = days[(days["hours_state"] == "zero") & (days["gauge"] == "live") & (days["dhp"] > 0)]
    typical = shut.groupby("well")["dht"].median()
    warm_enough = shut["dht"] >= shut["well"].map(typical) - COLD_MARGIN
    readings = shut.loc[warm_enough, ["well", "date", "dhp", "dht", "whp"]].sort_values(["well", "date"])

    previous = readings.groupby("well")[["date", "dhp"]].shift()
    consecutive = (readings["date"] - previous["date"]) == pd.Timedelta(days=1)
    readings["change"] = (readings["dhp"] - previous["dhp"]).where(consecutive)
    readings["stabilised"] = readings["change"].abs() < STABLE_CHANGE
    return readings.reset_index(drop=True)


def latest_stabilised(readings: pd.DataFrame, until: pd.Timestamp | None = None) -> pd.Series | None:
    stable = readings[readings["stabilised"]]
    if until is not None:
        stable = stable[stable["date"] <= until]
    if stable.empty:
        return None
    return stable.sort_values("date").iloc[-1]


def flowing(days: pd.DataFrame) -> pd.DataFrame:
    """Downhole pressure on days a well flowed for the whole day with a working gauge."""
    full = days[(days["hours_state"] == "full") & (days["flow"] == "production") & (days["gauge"] == "live")]
    return full.loc[full["dhp"] > 0, ["well", "date", "dhp", "dht", "whp"]].sort_values(["well", "date"])


def shut_in_periods(days: pd.DataFrame, readings: pd.DataFrame, min_readings: int = 1) -> pd.DataFrame:
    """Each producer's shut-in periods, with their readings and the pressure before shutting in."""
    from volve import wells

    rows = []
    for well in wells.wells_by_role(days)[wells.PRODUCER]:
        mine = wells.well_days(days, well, wells.PRODUCER)
        idle = mine["hours"].fillna(0) <= 0
        run = (idle != idle.shift()).cumsum()
        own = readings[readings["well"] == well].set_index("date")["dhp"]
        for _, span in idle[idle].groupby(run[idle]):
            first, last = span.index.min(), span.index.max()
            found = own[(own.index >= first) & (own.index <= last)]
            if len(found) < min_readings:
                continue
            before = mine.loc[: first - pd.Timedelta(days=1)]
            flowing_before = before[(before["hours"] > 0)].tail(1)
            usable = len(flowing_before) and flowing_before["gauge"].iloc[0] == "live"
            rows.append(
                {
                    "well": well,
                    "start": first,
                    "end": last,
                    "days": len(span),
                    "readings": len(found),
                    "before": float(flowing_before["dhp"].iloc[0]) if usable else np.nan,
                    "first": float(found.iloc[0]),
                    "last": float(found.iloc[-1]),
                    "last_day": (found.index[-1] - first).days + 1,
                }
            )
    return pd.DataFrame(
        rows, columns=["well", "start", "end", "days", "readings", "before", "first", "last", "last_day"]
    )


def build_up(readings: pd.DataFrame, period: pd.Series) -> pd.DataFrame:
    """Pressure by day shut in for one period from shut_in_periods.

    Day 0 is the last flowing day, when its gauge was working; day 1 is the first day shut in.
    """
    own = readings[(readings["well"] == period["well"]) & readings["date"].between(period["start"], period["end"])]
    curve = pd.DataFrame({"day": (own["date"] - period["start"]).dt.days + 1, "date": own["date"], "dhp": own["dhp"]})
    if not np.isnan(period["before"]):
        before = pd.DataFrame({"day": [0], "date": [period["start"] - pd.Timedelta(days=1)], "dhp": [period["before"]]})
        curve = pd.concat([before, curve], ignore_index=True)
    return curve.reset_index(drop=True)


def build_up_speed(periods: pd.DataFrame, readings: pd.DataFrame) -> pd.DataFrame:
    """Per producer: median pressure change from day 1 to day 2 and from day 2 to day 3 of its shut-in periods."""
    rows = []
    for well, group in periods[periods["readings"] >= 3].groupby("well"):
        changes = {2: [], 3: []}
        for _, period in group.iterrows():
            curve = build_up(readings, period).set_index("day")["dhp"]
            for day in (2, 3):
                if day in curve.index and day - 1 in curve.index:
                    changes[day].append(curve[day] - curve[day - 1])
        rows.append(
            {
                "well": well,
                "periods": len(group),
                "day_2_change": float(np.median(changes[2])) if changes[2] else np.nan,
                "day_3_change": float(np.median(changes[3])) if changes[3] else np.nan,
                "longest_days": int(group["last_day"].max()),
            }
        )
    return pd.DataFrame(rows)


def same_day(readings: pd.DataFrame) -> pd.DataFrame:
    """Pairs of producers with a shut-in reading on the same day, and the difference between them."""
    wide = readings.pivot_table(index="date", columns="well", values="dhp")
    rows = []
    names = list(wide.columns)
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            both = wide[[a, b]].dropna()
            for date, values in both.iterrows():
                rows.append({"date": date, "well_a": a, "well_b": b, "dhp_a": values[a], "dhp_b": values[b]})
    found = pd.DataFrame(rows, columns=["date", "well_a", "well_b", "dhp_a", "dhp_b"])
    found["difference"] = found["dhp_a"] - found["dhp_b"]
    return found.sort_values(["well_a", "well_b", "date"]).reset_index(drop=True)
