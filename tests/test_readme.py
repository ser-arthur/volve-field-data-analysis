"""Figures quoted in the README that docs/evidence-register.md doesn't list, and the README's links."""

import re
from pathlib import Path

import pandas as pd
import pytest

from volve import field, wells

ROOT = Path(__file__).resolve().parents[1]
TEXT = (ROOT / "README.md").read_text(encoding="utf-8")
START, END = pd.Timestamp("2008-02-12"), pd.Timestamp("2016-09-17")
BARRELS = 6.2898


def test_links_to_files_in_the_repository_work():
    links = re.findall(r"\]\((?!http)([^)#]+)\)", TEXT)
    assert links
    assert not [link for link in links if not (ROOT / link).exists()]


def test_wells_table(days):
    for _, life in wells.lives(days).iterrows():
        well, role = life["well"], life["role"]
        volume, fluid = ("oil", "oil") if role == wells.PRODUCER else ("wi", "water")
        rows = days[(days["well"] == well) & (days["role"] == role)]
        start, end = max(START, life["start"]), min(END, life["end"])
        total = rows[volume].sum() / 1e6
        assert f"| {well} | {start:%b %Y} to {end:%b %Y} | {total:.2f} {fluid} |" in TEXT


def test_rows_and_totals(daily, monthly, days):
    assert f"{len(daily):,} daily rows" in TEXT

    keys = ["well", "year", "month"]
    columns = ["hours", "oil", "gas", "water", "wi"]
    by_day = daily.assign(year=daily["date"].dt.year, month=daily["date"].dt.month).groupby(keys)[columns].sum()
    by_month = monthly.set_index(keys)[columns].fillna(0)
    assert (by_day.loc[by_month.index] - by_month).abs().max().max() < 0.01

    total, peak = days["oil"].sum() / 1e6, field.field_monthly(days)["oil_rate"].max()
    assert f"{total:.2f} million Sm³, or {total * BARRELS:.0f} million barrels" in TEXT
    assert f"{peak:,.0f} Sm³ a day, or {round(peak * BARRELS, -3):,.0f} barrels" in TEXT


def test_gauge_labels_and_shared_gas_oil_ratio(days):
    gauged = days[days["has_row"] & (days["gauge"] != "absent")]
    f12 = gauged[gauged["well"] == "F-12"]
    assert f"zero in the {(f12['gauge'] == 'failed').sum():,} rows that follow" in TEXT
    assert f"a pressure of {f12['dhp'].mean():.0f} bar" in TEXT
    assert f"live readings average {f12.loc[f12['gauge'] == 'live', 'dhp'].mean():.0f}" in TEXT
    assert f"{(gauged['gauge'] == 'live').mean():.0%} of the readings are live" in TEXT

    regimes = field.gor_regimes(days)
    shared = regimes.loc[regimes["common_ratio"], "months"].sum()
    assert f"{shared} of the {regimes['months'].sum()} months from July 2008 to August 2016" in TEXT


def test_production_and_decline(days):
    cut = field.field_series(days, monthly=True)["water_cut"]
    assert f"was {cut['2013-07-01']:.0f}% by July 2013" in TEXT
    by_well = days.groupby("well")["oil"].sum()
    assert f"F-12 and F-14 produced {by_well[['F-12', 'F-14']].sum() / by_well.sum():.0%} of the field's oil" in TEXT

    f12 = days[(days["well"] == "F-12") & (days["hours"] > 0)]
    yearly = f12.groupby(f12["date"].dt.year)[["oil", "water", "hours"]].sum()
    oil, liquid = (24 * v / yearly["hours"] for v in (yearly["oil"], yearly["oil"] + yearly["water"]))
    assert f"oil fell from {oil[2009]:,.0f} to {oil[2014]:,.0f} Sm³ per day of flow" in TEXT
    assert liquid.loc[2009:2014].to_numpy() == pytest.approx(5000, abs=350)
    assert "oil and water together stayed near 5,000" in TEXT

    assert liquid[2015] < liquid[2014] / 3
    assert "less than a third of the liquid it had before" in TEXT
    after = f12.loc[f12["date"] > "2014-12-31", "oil"].sum() / 1e6
    assert f"another {after:.2f} million Sm³ of oil" in TEXT
    last = wells.well_series(days, "F-12", wells.PRODUCER, monthly=True)["water_cut"].iloc[-1]
    assert f"its water cut was back up to {last:.0f}%" in TEXT

    rates = wells.rate_while_flowing(days, START, END).pivot(index="year", columns="well", values="rate")
    assert (rates.loc[2013:].idxmax(axis=1) == "F-11").all()
