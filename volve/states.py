"""Classify every well-day and every downhole gauge reading.

Each well gets one entry per calendar day from its first row to its last, so a
date the sheet leaves out becomes an explicit "no_row" entry. Each entry gets:

- hours_state: no_row, blank, zero, partial or full;
- flow: production, injection or none, from the volumes booked that day;
- role: producer or injector, from the operator's FLOW_KIND column;
- gauge: the state of the downhole pressure and temperature gauge;
- dp_tubing_state: whether the tubing pressure drop can be used.

Three flags mark bookings that don't fit together: volume against zero hours,
hours on stream with no volume, and negative volume.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from volve import rates
from volve.data import PRODUCED, VOLUMES

HOURS_STATES = ("no_row", "blank", "zero", "partial", "full")
FLOWS = ("production", "injection", "none")
GAUGE_STATES = ("absent", "missing", "commissioning", "failed", "dropout", "frozen", "partial_outage", "live")
NO_ROW_CONTEXTS = ("field_producing", "injection_only", "field_down")

FULL_DAY_HOURS = 23.5
SPRING_CHANGE_FULL_DAY_HOURS = 22.5

FAILED_MIN_DAYS = 30
FROZEN_MIN_REPEATS = 2
FROZEN_DECIMALS = 3
OUTAGE_MAX_RATIO = 0.97
OUTAGE_RATIO_MATCH = 0.01
OUTAGE_TEMPERATURE_SHARE = 0.95

ROLES = {"production": "producer", "injection": "injector"}


def is_spring_clock_change(dates: pd.Series) -> pd.Series:
    """The last Sunday of March, when the clocks go forward and the day has 23 hours."""
    return (dates.dt.month == 3) & (dates.dt.day_of_week == 6) & (dates.dt.day >= 25)


def expand_calendar(daily: pd.DataFrame) -> pd.DataFrame:
    frames = []
    for well, rows in daily.groupby("well", sort=True):
        rows = rows.set_index("date")
        span = pd.date_range(rows.index.min(), rows.index.max(), freq="D", name="date")
        full = rows.reindex(span)
        full["well"] = well
        full["has_row"] = full.index.isin(rows.index)
        frames.append(full.reset_index())
    return pd.concat(frames, ignore_index=True)


def hours_state(days: pd.DataFrame) -> pd.Series:
    full_day = np.where(is_spring_clock_change(days["date"]), SPRING_CHANGE_FULL_DAY_HOURS, FULL_DAY_HOURS)
    state = np.select(
        [~days["has_row"], days["hours"].isna(), days["hours"] == 0, days["hours"] >= full_day],
        ["no_row", "blank", "zero", "full"],
        default="partial",
    )
    return pd.Series(state, index=days.index)


def flow(days: pd.DataFrame) -> pd.Series:
    produced = (days[PRODUCED].fillna(0) > 0).any(axis=1)
    injected = days["wi"].fillna(0) > 0
    return pd.Series(np.select([produced, injected], ["production", "injection"], default="none"), index=days.index)


def no_row_context(days: pd.DataFrame) -> pd.Series:
    """What the rest of the field was doing on a date a well has no row."""
    present = days[days["has_row"]]
    producing = present[present["flow"] == "production"].groupby("date").size()
    injecting = present[present["role"] == "injector"].groupby("date")["hours"].sum()
    dates = days["date"]
    context = np.select(
        [dates.map(producing).fillna(0) > 0, dates.map(injecting).fillna(0) > 0],
        ["field_producing", "injection_only"],
        default="field_down",
    )
    return pd.Series(context, index=days.index).where(~days["has_row"])


def gauge_state(well_days: pd.DataFrame) -> pd.Series:
    """Classify one well's downhole gauge, day by day. Rows must be in date order.

    commissioning: any reading before the well's first day of production. Gauges
    come on part-way through days while a well is brought into service, so these
    readings can't be used as service data.
    failed: zero from the day after the last positive reading to the end of the
    record, for at least FAILED_MIN_DAYS days.
    dropout: any other zero reading.
    frozen: the same pressure, to 0.001 bar, repeated on at least FROZEN_MIN_REPEATS
    consecutive days after the first. A working gauge's daily average always moves,
    so a repeated value is a held copy. The first day of the run is kept as live.
    partial_outage: pressure and temperature both sit at the same fraction of the
    previous day's reading, or of the next day's, the signature of a gauge that
    stopped or came back part-way through the day while the missing hours counted
    as zero. A well's own response never moves both by the same fraction: shutting
    in raises the pressure while the temperature falls. A day the well produced with
    the gauge below OUTAGE_TEMPERATURE_SHARE of its usual producing temperature
    counts too. The gauge sits near the reservoir and stays hot while the well
    flows, so a colder average includes hours without a true reading.
    """
    p = well_days["dhp"]
    t = well_days["dht"]
    has_row = well_days["has_row"]
    state = pd.Series(np.where(has_row, "missing", None), index=well_days.index, dtype=object)
    positive = p > 0
    if not positive.any():
        state[has_row] = "absent"
        return state

    state[positive] = "live"
    state[p == 0] = "dropout"

    last_positive = well_days.index[positive][-1]
    tail = (p == 0) & (well_days.index > last_positive)
    if tail.sum() >= FAILED_MIN_DAYS:
        state[tail] = "failed"

    previous_p = p.shift(1)
    previous_t = t.shift(1)

    repeat = positive & (p.round(FROZEN_DECIMALS) == previous_p.round(FROZEN_DECIMALS))
    repeats_in_run = repeat.groupby((~repeat).cumsum()).transform("sum")
    state[repeat & (repeats_in_run >= FROZEN_MIN_REPEATS)] = "frozen"

    def same_fraction(other_p: pd.Series, other_t: pd.Series) -> pd.Series:
        ratio_p = p / other_p
        ratio_t = t / other_t
        return (
            positive
            & (other_p > 0)
            & (t > 0)
            & (other_t > 0)
            & (ratio_p < OUTAGE_MAX_RATIO)
            & (ratio_t < OUTAGE_MAX_RATIO)
            & ((ratio_p - ratio_t).abs() < OUTAGE_RATIO_MATCH)
        )

    state[same_fraction(previous_p, previous_t) | same_fraction(p.shift(-1), t.shift(-1))] = "partial_outage"

    producing = (well_days["flow"] == "production") & (well_days["hours"] > 0)
    working = producing & (state == "live")
    state[working & (t < OUTAGE_TEMPERATURE_SHARE * t[working].median())] = "partial_outage"

    if producing.any():
        first_production = well_days.loc[producing, "date"].min()
        state[p.notna() & (well_days["date"] < first_production)] = "commissioning"
    return state


def dp_tubing_state(days: pd.DataFrame) -> pd.Series:
    """The tubing pressure drop is calculated from the downhole gauge, so it fails with it."""
    state = np.select(
        [days["dp_tubing"].isna(), days["gauge"].isin(["failed", "dropout"])],
        ["missing", "from_failed_gauge"],
        default="valid",
    )
    return pd.Series(state, index=days.index)


def classify(daily: pd.DataFrame) -> pd.DataFrame:
    days = expand_calendar(daily)
    days["hours_state"] = hours_state(days)
    days["flow"] = flow(days)
    days["role"] = days["flow_kind"].map(ROLES)
    days["no_row_context"] = no_row_context(days)
    days["volume_without_hours"] = (days["hours_state"] == "zero") & (days[VOLUMES].fillna(0) != 0).any(axis=1)
    days["hours_without_volume"] = (days["hours"] > 0) & (days["flow"] == "none")
    days["negative_volume"] = (days[VOLUMES] < 0).any(axis=1)
    days["gauge"] = pd.concat([gauge_state(rows) for _, rows in days.groupby("well", sort=False)]).reindex(days.index)
    days["dp_tubing_state"] = dp_tubing_state(days)
    for column in ["oil", "gas", "water", "wi"]:
        days[f"{column}_rate"] = rates.rate_per_day(days[column], days["hours"])
    days["liquid_rate"] = days["oil_rate"] + days["water_rate"]
    return days
