"""Turn volumes into rates.

A daily rate is the day's volume scaled to 24 hours on stream, so a well that
flowed for eight hours is compared at the rate it flowed. A monthly average rate
is the month's volume divided by the days in the calendar month, so downtime
lowers it.
"""

from __future__ import annotations

from collections.abc import Iterable

import pandas as pd


def rate_per_day(volume: pd.Series, hours: pd.Series) -> pd.Series:
    """Volume per 24 hours on stream. No rate where hours are zero or blank."""
    on_stream = hours > 0
    return (volume * 24 / hours.where(on_stream)).where(on_stream)


def monthly_totals(days: pd.DataFrame, column: str, wells: Iterable[str] | None = None) -> pd.Series:
    selected = days if wells is None else days[days["well"].isin(list(wells))]
    return selected.groupby(selected["date"].dt.to_period("M"))[column].sum()


def monthly_average_rate(days: pd.DataFrame, column: str, wells: Iterable[str] | None = None) -> pd.Series:
    totals = monthly_totals(days, column, wells)
    return totals / totals.index.days_in_month


def last_complete_month(days: pd.DataFrame) -> pd.Period:
    """The last calendar month that ended before production stopped."""
    produced = days[(days["flow"] == "production") & (days["hours"] > 0)]
    end = produced["date"].max()
    month = end.to_period("M")
    return month if end.normalize() == month.end_time.normalize() else month - 1
