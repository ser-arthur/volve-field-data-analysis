import json

import numpy as np
import pandas as pd
import pytest
import site_figures

from dashboard import export, style, text
from volve import field, wells


@pytest.fixture(scope="module")
def tables(days):
    return json.loads(json.dumps(export.tables(days)))


def test_days_and_months_count_from_1970():
    assert export.day(pd.Timestamp("1970-01-02")) == 1
    assert export.month(pd.Period("1971-03")) == 14
    assert export.month(pd.Timestamp("2008-02-12")) == 457


def test_the_record_runs_from_first_to_last_day_on_stream(tables):
    assert tables["start"] == export.day(pd.Timestamp("2008-02-12"))
    assert tables["end"] == export.day(pd.Timestamp("2016-09-17"))


@pytest.mark.parametrize(("name", "monthly"), [("daily", False), ("monthly", True)])
def test_field_tables_hold_the_package_series(days, tables, name, monthly):
    table = tables["field"][name]
    series = field.field_series(days, monthly=monthly)
    first = export.month(series.index[0]) if monthly else export.day(series.index[0])
    offset = table["first"] - first
    for column in ["oil", "water", "gas", "wi", "water_cut", "gor", "vrr", "cum_vrr"]:
        shown = np.array(table[column], dtype=float)
        expected = series[column].to_numpy()[offset : offset + len(shown)]
        np.testing.assert_allclose(shown, expected, atol=0.006, err_msg=column)


def test_each_life_has_an_unbroken_daily_table(days, tables):
    for life, exported in zip(wells.lives(days).itertuples(), tables["wells"], strict=True):
        assert (exported["well"], exported["role"]) == (life.well, life.role)
        daily = exported["daily"]
        days_in_range = min(exported["end"], tables["end"]) - max(exported["start"], tables["start"]) + 1
        assert daily["first"] == max(exported["start"], tables["start"])
        assert len(daily["hours"]) == len(daily["state"]) == days_in_range


def test_f12_carries_its_failed_gauge_and_its_events(tables):
    f12 = next(w for w in tables["wells"] if w["label"] == "F-12")
    failed = export.day(pd.Timestamp("2010-10-12"))
    assert f12["gauge_failed"] == failed
    assert [e["when"] for e in f12["events"]] == ["24–25 May 2008", "30 November to 31 December 2014"]
    assert max(tables["pressure"]["flowing"]["F-12"]["day"]) < failed
    assert max(tables["pressure"]["shut_in"]["F-12"]["day"]) < failed


def test_no_pressure_reading_is_zero(tables):
    for kind in ["flowing", "shut_in"]:
        assert all(min(rows["dhp"]) > 100 for rows in tables["pressure"][kind].values())


def test_the_site_shares_the_colours_and_the_text(tables):
    assert tables["colours"]["wells"] == style.WELLS
    assert tables["text"]["field_intro"] == text.FIELD_INTRO
    assert tables["text"]["voidage"] == {"monthly": text.voidage_plotted(True), "daily": text.voidage_plotted(False)}


def test_the_expected_site_figures_are_current(days):
    saved = json.loads(site_figures.OUTPUT.read_text(encoding="utf-8"))
    built = json.loads(json.dumps(site_figures.build(days)))
    assert saved == built, "run python -m tests.site_figures"
