import pandas as pd
import pytest

from volve import wells

START, END = pd.Timestamp("2008-02-12"), pd.Timestamp("2016-09-17")


def test_producers_and_injectors_by_role(days):
    assert wells.wells_by_role(days) == {
        "producer": ["F-12", "F-14", "F-11", "F-15 D", "F-1 C", "F-5"],
        "injector": ["F-4", "F-5"],
    }


def test_each_life_runs_from_first_to_last_day_with_volume_in_the_role(days):
    found = {(r.well, r.role): (str(r.start.date()), str(r.end.date())) for r in wells.lives(days).itertuples()}
    assert len(found) == 8
    assert found[("F-5", "injector")] == ("2008-08-26", "2016-04-06")
    assert found[("F-5", "producer")] == ("2016-04-20", "2016-08-26")
    assert found[("F-14", "producer")] == ("2008-07-13", "2016-07-13")
    assert found[("F-4", "injector")] == ("2008-04-23", "2016-09-19")


def test_monthly_rate_is_averaged_over_the_days_of_the_month_in_the_wells_life(days):
    series = wells.well_series(days, "F-14", "producer", monthly=True)
    july = series.loc[pd.Timestamp("2008-07-01")]
    assert july["days"] == 19
    assert july["oil"] == pytest.approx(51_285.08 / 19, abs=0.01)


def test_cumulative_oil_ends_at_the_wells_total(days):
    for monthly in (True, False):
        series = wells.well_series(days, "F-12", "producer", monthly=monthly)
        assert series["cum_oil"].iloc[-1] == pytest.approx(4.5796, abs=0.0001)
        assert series["cum_oil"].is_monotonic_increasing


def test_daily_ratios_are_blank_on_a_negative_volume(days):
    series = wells.well_series(days, "F-12", "producer", monthly=False)
    assert series.loc[pd.Timestamp("2008-04-23"), "water"] == pytest.approx(-14.19)
    assert pd.isna(series.loc[pd.Timestamp("2008-04-23"), "water_cut"])
    assert series["water_cut"].dropna().between(0, 100).all()


def test_f12_water_cut_either_side_of_its_december_2014_shut_in(days):
    series = wells.well_series(days, "F-12", "producer", monthly=True)
    assert series.loc[pd.Timestamp("2014-11-01"), "water_cut"] == pytest.approx(96.2, abs=0.05)
    assert series.loc[pd.Timestamp("2014-12-01"), "hours"] == 0
    assert series.loc[pd.Timestamp("2015-01-01"), "water_cut"] == pytest.approx(31.1, abs=0.05)
    assert series.loc[pd.Timestamp("2015-12-01"), "water_cut"] == pytest.approx(77.5, abs=0.05)


def test_injector_series_is_injected_water_per_day(days):
    series = wells.well_series(days, "F-4", "injector", monthly=True)
    assert list(series.columns) == ["wi", "hours", "days"]
    assert series.loc[pd.Timestamp("2016-08-01"), "wi"] == pytest.approx(132_382.88 / 31, abs=0.01)


def test_f5_as_a_producer_covers_only_its_producing_life(days):
    series = wells.well_series(days, "F-5", "producer", monthly=False)
    assert series.index.min() == pd.Timestamp("2016-04-20")
    assert series.index.max() == pd.Timestamp("2016-08-26")
    assert series["cum_oil"].iloc[-1] == pytest.approx(0.04116, abs=0.00001)


def test_f12_stops_of_five_days_or_more(days):
    found = wells.stops(days, "F-12", "producer")
    assert [(str(r.start.date()), r.days) for r in found.itertuples()] == [
        ("2009-08-30", 6),
        ("2010-08-16", 12),
        ("2011-06-21", 10),
        ("2011-10-16", 20),
        ("2012-01-03", 11),
        ("2012-08-14", 46),
        ("2013-03-12", 13),
        ("2014-01-19", 5),
        ("2014-05-16", 9),
        ("2014-08-20", 5),
        ("2014-11-30", 32),
    ]


def test_uptime_over_each_producers_own_life_in_hours(days):
    found = wells.uptime(days, "producer", START, END).set_index("well")["uptime"].round(1).to_dict()
    assert found == {"F-1 C": 58.0, "F-11": 94.1, "F-12": 87.5, "F-14": 89.5, "F-15 D": 82.2, "F-5": 96.0}


def test_uptime_follows_the_range(days):
    found = wells.uptime(days, "producer", pd.Timestamp("2014-12-01"), pd.Timestamp("2014-12-31")).set_index("well")
    assert found.loc["F-12", "uptime"] == 0
    assert found.loc["F-12", "days"] == 31


def test_rate_while_flowing_by_year(days):
    found = wells.rate_while_flowing(days, START, END).set_index(["well", "year"])["rate"].round(0)
    assert len(found) == 29
    assert found[("F-12", 2009)] == 4582
    assert found[("F-12", 2014)] == 202
    assert found[("F-12", 2015)] == 568
    assert found[("F-14", 2016)] == 119
    assert found[("F-5", 2016)] == 332


def test_lives_list_producers_then_injectors_each_by_start_date(days):
    assert wells.activity_rows(days) == [
        ("F-12", "F-12"),
        ("F-14", "F-14"),
        ("F-11", "F-11"),
        ("F-15 D", "F-15 D"),
        ("F-1 C", "F-1 C"),
        ("F-5 producing", "F-5"),
        ("F-4", "F-4"),
        ("F-5 injecting", "F-5"),
    ]


def test_activity_covers_every_day_of_every_life(days):
    found = wells.activity(days, START, pd.Timestamp("2016-09-19"))
    counts = found.groupby(["well", "state"]).size()
    assert counts[("F-12", "producing all day")] == 2511
    assert counts[("F-12", "producing part of the day")] == 327
    assert counts[("F-12", "shut in")] == 267
    assert counts["F-12"].sum() == 3105
    f5 = found[found["well"] == "F-5"]
    assert (f5["state"].str.startswith("producing")).sum() == 129
    assert set(found["state"]) == set(wells.ACTIVITY)


def test_producers_start_dates(days):
    lives = wells.lives(days)
    starts = {r.well: f"{r.start:%B %Y}" for r in lives[lives["role"] == "producer"].itertuples()}
    assert starts == {
        "F-12": "February 2008",
        "F-14": "July 2008",
        "F-11": "July 2013",
        "F-15 D": "January 2014",
        "F-1 C": "April 2014",
        "F-5": "April 2016",
    }
