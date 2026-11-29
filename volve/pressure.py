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
"""

from __future__ import annotations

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
