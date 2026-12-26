"""Field-level figures behind the Field Overview page.

Volumes are summed as booked. A day's volume is that day's rate in Sm³/d, and a
month's average rate is its volume divided by the days in the calendar month.
Ratios use surface volumes: VRR here is injected water over produced oil plus
water at standard conditions.
"""

from __future__ import annotations

from dataclasses import dataclass
from dataclasses import field as dataclass_field

import numpy as np
import pandas as pd

from volve import rates

VOLUMES = ["oil", "gas", "water", "wi"]
WATER_ARRIVAL_CUT = 5.0
WATER_ARRIVAL_MONTHS = 3
COMMON_RATIO_SPREAD = 1e-4
MIN_HOURS_FOR_RATE = 120
MIN_LIQUID_FOR_RATIO = 100.0


def _ratio(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    return numerator / denominator.where(denominator != 0)


def _add_ratios(frame: pd.DataFrame) -> pd.DataFrame:
    liquid = frame["oil"] + frame["water"]
    frame["water_cut"] = 100 * _ratio(frame["water"], liquid)
    frame["gor"] = _ratio(frame["gas"], frame["oil"])
    frame["vrr"] = _ratio(frame["wi"], liquid)
    return frame


def _active(days: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    on = days[days["has_row"] & (days["hours"] > 0)]
    return on[on["flow"] == "production"], on[on["flow"] == "injection"]


def field_daily(days: pd.DataFrame) -> pd.DataFrame:
    present = days[days["has_row"]]
    daily = present.groupby("date")[VOLUMES].sum()
    producing, injecting = _active(days)
    daily["producers"] = producing.groupby("date")["well"].nunique().reindex(daily.index, fill_value=0)
    daily["injectors"] = injecting.groupby("date")["well"].nunique().reindex(daily.index, fill_value=0)
    return _add_ratios(daily)


def field_monthly(days: pd.DataFrame) -> pd.DataFrame:
    present = days[days["has_row"]]
    monthly = present.groupby(present["date"].dt.to_period("M"))[VOLUMES].sum()
    in_month = monthly.index.days_in_month
    for column in VOLUMES:
        monthly[f"{column}_rate"] = monthly[column] / in_month
    monthly["liquid_rate"] = monthly["oil_rate"] + monthly["water_rate"]
    monthly = _add_ratios(monthly)
    cumulative = monthly[["oil", "water", "wi"]].cumsum()
    monthly["cum_vrr"] = _ratio(cumulative["wi"], cumulative["oil"] + cumulative["water"])
    producing, injecting = _active(days)
    monthly["producers"] = (
        producing.groupby(producing["date"].dt.to_period("M"))["well"].nunique().reindex(monthly.index, fill_value=0)
    )
    monthly["injectors"] = (
        injecting.groupby(injecting["date"].dt.to_period("M"))["well"].nunique().reindex(monthly.index, fill_value=0)
    )
    return monthly


def field_series(days: pd.DataFrame, monthly: bool) -> pd.DataFrame:
    """Field rates (Sm³/d) and ratios on a time index, by day or by calendar month.

    Monthly rates are monthly volumes divided by the days in the month. Daily
    ratios are left blank on days with under MIN_LIQUID_FOR_RATIO Sm³ of liquid,
    where a few cubic metres would make them meaningless, and on days when a
    volume was booked as a negative figure. The negative figures stay in the
    rates and cumulative totals, which they correct.
    """
    if monthly:
        source = field_monthly(days)
        series = pd.DataFrame(
            {
                "oil": source["oil_rate"],
                "water": source["water_rate"],
                "gas": source["gas_rate"],
                "wi": source["wi_rate"],
                "water_cut": source["water_cut"],
                "gor": source["gor"],
                "vrr": source["vrr"],
                "cum_vrr": source["cum_vrr"],
            }
        )
        series.index = source.index.to_timestamp()
    else:
        source = field_daily(days)
        series = source[["oil", "water", "gas", "wi", "water_cut", "gor", "vrr"]].copy()
        small = (source["oil"] + source["water"]) < MIN_LIQUID_FOR_RATIO
        negative = (source[["oil", "water", "gas"]] < 0).any(axis=1)
        series.loc[small | negative, ["water_cut", "gor", "vrr"]] = np.nan
        cumulative = source[["oil", "water", "wi"]].cumsum()
        series["cum_vrr"] = _ratio(cumulative["wi"], cumulative["oil"] + cumulative["water"])
    series["liquid"] = series["oil"] + series["water"]
    series.index.name = "date"
    return series


def cumulative_volumes(days: pd.DataFrame) -> pd.DataFrame:
    """Field cumulative oil and water injected, in million Sm³, by day."""
    daily = days[days["has_row"]].groupby("date")[["oil", "wi"]].sum().cumsum() / 1e6
    return daily.rename(columns={"oil": "cum_oil", "wi": "cum_wi"})


def vrr_deficit_months(monthly: pd.DataFrame) -> list[pd.Period]:
    produced = monthly["oil"] + monthly["water"]
    return list(monthly.index[(monthly["wi"] < produced) & (produced > 0)])


def active_wells(days: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> dict[str, list[str]]:
    """Wells that produced or injected in the range, each list in the order the wells started in that role."""
    producing, injecting = _active(days)

    def in_start_order(frame: pd.DataFrame) -> list[str]:
        started = frame.groupby("well")["date"].min().sort_values()
        present = set(frame.loc[frame["date"].between(start, end), "well"])
        return [well for well in started.index if well in present]

    return {"producers": in_start_order(producing), "injectors": in_start_order(injecting)}


def water_arrival(days: pd.DataFrame) -> dict:
    """First month a producer's water cut reaches WATER_ARRIVAL_CUT and stays there for WATER_ARRIVAL_MONTHS."""
    producing, _ = _active(days)
    producing = producing[producing["role"] == "producer"]
    monthly = producing.groupby(["well", producing["date"].dt.to_period("M")])[["oil", "water"]].sum()
    monthly["water_cut"] = 100 * _ratio(monthly["water"], monthly["oil"] + monthly["water"])
    arrival, from_start = {}, []
    for well, series in monthly["water_cut"].groupby(level="well"):
        series = series.droplevel("well")
        above = series >= WATER_ARRIVAL_CUT
        sustained = above.rolling(WATER_ARRIVAL_MONTHS).sum().shift(-(WATER_ARRIVAL_MONTHS - 1)) == WATER_ARRIVAL_MONTHS
        if not sustained.any():
            continue
        month = sustained.idxmax()
        if month == series.index[0]:
            from_start.append(well)
        else:
            arrival[well] = month
    return {"arrival": dict(sorted(arrival.items(), key=lambda item: item[1])), "from_start": sorted(from_start)}


def water_cut_crossing(monthly: pd.DataFrame, level: float) -> pd.Period | None:
    """First month the field's water cut reaches `level` and never falls back below it."""
    cut = monthly["water_cut"].dropna()
    below = cut < level
    if below.iloc[-1]:
        return None
    last_below = below[below].index.max() if below.any() else None
    after = cut.index[cut.index > last_below] if last_below is not None else cut.index
    return after[0]


def gor_regimes(days: pd.DataFrame) -> pd.DataFrame:
    """Months where gas was booked to every well with one field-wide gas-oil ratio, and months where it wasn't."""
    producing, _ = _active(days)
    producing = producing[producing["oil"] > 0].assign(gor=lambda f: f["gas"] / f["oil"])
    shared = producing.groupby("date").filter(lambda g: len(g) >= 2)
    spread = shared.groupby("date")["gor"].agg(lambda g: (g.max() - g.min()) / g.mean())
    by_month = (spread < COMMON_RATIO_SPREAD).groupby(spread.index.to_period("M")).mean() >= 0.5
    run = (by_month != by_month.shift()).cumsum()
    return pd.DataFrame(
        [
            {
                "start": months.index.min(),
                "end": months.index.max(),
                "months": len(months),
                "common_ratio": bool(months.iloc[0]),
            }
            for _, months in by_month.groupby(run)
        ]
    )


def field_stops(days: pd.DataFrame, min_days: int = 5) -> pd.DataFrame:
    """Runs of days, between first and last production, on which no producer produced."""
    producing, _ = _active(days)
    produced_on = set(producing["date"])
    calendar = pd.date_range(producing["date"].min(), producing["date"].max(), freq="D")
    idle = pd.Series([day not in produced_on for day in calendar], index=calendar)
    run = (idle != idle.shift()).cumsum()
    stops = [
        {"start": span.index.min(), "end": span.index.max(), "days": len(span)}
        for _, span in idle[idle].groupby(run[idle])
        if len(span) >= min_days
    ]
    return pd.DataFrame(stops, columns=["start", "end", "days"])


def injection_efficiency(days: pd.DataFrame) -> pd.Series:
    """Oil produced per unit of water injected, by year."""
    present = days[days["has_row"]]
    yearly = present.groupby(present["date"].dt.year)[["oil", "wi"]].sum()
    return _ratio(yearly["oil"], yearly["wi"]).dropna()


def well_rate_vs_cumulative(days: pd.DataFrame) -> pd.DataFrame:
    """Each producer's monthly oil rate while flowing, against its cumulative oil at the end of the month.

    The rate uses only days with hours on stream. Cumulative oil includes every
    day, so oil booked against zero hours still counts towards the total.
    """
    present = days[days["has_row"] & (days["role"] == "producer")]
    present = present.assign(flowing_oil=present["oil"].where(present["hours"] > 0, 0.0))
    monthly = (
        present.groupby(["well", present["date"].dt.to_period("M")])[["oil", "flowing_oil", "hours"]]
        .sum()
        .reset_index()
        .rename(columns={"date": "month"})
    )
    monthly["cum_oil"] = monthly.groupby("well")["oil"].cumsum()
    monthly = monthly[(monthly["hours"] >= MIN_HOURS_FOR_RATE) & (monthly["oil"] > 0)].copy()
    monthly["oil_rate"] = rates.rate_per_day(monthly["flowing_oil"], monthly["hours"])
    return monthly.drop(columns="flowing_oil").reset_index(drop=True)


@dataclass
class Totals:
    oil: float
    injected: float
    vrr: float


def totals(days: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> Totals:
    """Oil and injected water over the range, in million Sm³, and water injected per Sm³ of oil and water produced."""
    volumes = days.loc[days["date"].between(start, end), VOLUMES].sum()
    liquid = volumes["oil"] + volumes["water"]
    return Totals(
        oil=volumes["oil"] / 1e6,
        injected=volumes["wi"] / 1e6,
        vrr=volumes["wi"] / liquid if liquid else np.nan,
    )


@dataclass
class Headline:
    start: pd.Timestamp
    end: pd.Timestamp
    period: pd.Period | None
    oil_rate: float
    water_cut: float
    vrr: float
    producers: list[str] = dataclass_field(default_factory=list)
    injectors: list[str] = dataclass_field(default_factory=list)


def _complete_month(days: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> pd.Period | None:
    last = min(end.to_period("M"), rates.last_complete_month(days))
    if last.end_time.normalize() > end:
        last -= 1
    return last if last.start_time >= start.normalize() else None


def headline(days: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> Headline:
    """Figures for the last complete calendar month in the range, or for the range itself if it holds none."""
    period = _complete_month(days, start, end)
    if period is not None:
        start, end = period.start_time.normalize(), period.end_time.normalize()
    present = days[days["has_row"]]
    window = present[present["date"].between(start, end)]
    totals = window[VOLUMES].sum()
    span = (end - start).days + 1
    liquid = totals["oil"] + totals["water"]
    wells = active_wells(days, start, end)
    return Headline(
        start=start,
        end=end,
        period=period,
        oil_rate=totals["oil"] / span,
        water_cut=100 * totals["water"] / liquid if liquid else np.nan,
        vrr=totals["wi"] / liquid if liquid else np.nan,
        producers=wells["producers"],
        injectors=wells["injectors"],
    )
