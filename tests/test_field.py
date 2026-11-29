import pandas as pd
import pytest

from volve import field


@pytest.fixture(scope="module")
def monthly(days):
    return field.field_monthly(days)


def test_monthly_rates_are_volumes_divided_by_calendar_days(monthly):
    aug = monthly.loc[pd.Period("2016-08")]
    assert aug["oil_rate"] == pytest.approx(805.0, abs=0.1)
    assert aug["oil_rate"] == pytest.approx(aug["oil"] / 31)


def test_peak_month_volume_is_shown_as_a_daily_rate(monthly):
    peak = monthly["oil"].idxmax()
    assert peak == pd.Period("2008-12")
    assert monthly.loc[peak, "oil"] == pytest.approx(276_639, abs=1)
    assert monthly.loc[peak, "oil_rate"] == pytest.approx(276_639 / 31, abs=0.1)


def test_august_2016_water_cut_and_surface_vrr(monthly):
    aug = monthly.loc[pd.Period("2016-08")]
    assert aug["water_cut"] == pytest.approx(80.2, abs=0.05)
    assert aug["vrr"] == pytest.approx(1.05, abs=0.005)


def test_cumulative_surface_vrr_over_the_field_life_is_1_196(monthly):
    assert monthly["cum_vrr"].iloc[-1] == pytest.approx(1.196, abs=0.0005)


def test_eight_months_withdrew_more_than_was_injected(monthly):
    deficit = field.vrr_deficit_months(monthly)
    assert [str(m) for m in deficit] == [
        "2008-02",
        "2008-03",
        "2008-04",
        "2008-09",
        "2009-03",
        "2009-04",
        "2012-10",
        "2015-01",
    ]


def test_producers_and_injectors_counted_per_month(monthly):
    aug = monthly.loc[pd.Period("2016-08")]
    assert aug["producers"] == 3
    assert aug["injectors"] == 1


def test_wells_active_in_august_2016(days):
    active = field.active_wells(days, pd.Timestamp("2016-08-01"), pd.Timestamp("2016-08-31"))
    assert active == {"producers": ["F-11", "F-12", "F-5"], "injectors": ["F-4"]}


def test_field_daily_volumes_are_daily_rates(days):
    daily = field.field_daily(days)
    assert daily.loc[pd.Timestamp("2016-09-17"), "oil"] == pytest.approx(180, abs=1)
    assert daily.loc[pd.Timestamp("2016-09-17"), "producers"] == 1


def test_water_arrival_month_per_producer(days):
    arrival = field.water_arrival(days)
    assert {w: str(m) for w, m in arrival["arrival"].items()} == {
        "F-14": "2009-06",
        "F-12": "2009-10",
        "F-11": "2013-09",
        "F-1 C": "2014-06",
        "F-15 D": "2015-02",
    }
    assert arrival["from_start"] == ["F-5"]


def test_field_water_cut_passes_50_percent_in_june_2010_and_stays_above(monthly):
    assert field.water_cut_crossing(monthly, 50) == pd.Period("2010-06")


def test_gas_allocation_regimes(days):
    regimes = field.gor_regimes(days)
    found = [(str(r.start), str(r.end), r.common_ratio) for r in regimes.itertuples()]
    assert found == [
        ("2008-07", "2009-05", True),
        ("2009-06", "2009-06", False),
        ("2009-07", "2011-06", True),
        ("2011-07", "2014-04", False),
        ("2014-05", "2016-08", True),
    ]


def test_six_field_stops_of_five_days_or_more(days):
    stops = field.field_stops(days, min_days=5)
    found = [(str(r.start.date()), str(r.end.date()), r.days) for r in stops.itertuples()]
    assert found == [
        ("2010-08-16", "2010-08-27", 12),
        ("2011-06-21", "2011-06-30", 10),
        ("2011-10-16", "2011-11-04", 20),
        ("2012-01-03", "2012-01-13", 11),
        ("2012-08-14", "2012-09-28", 46),
        ("2014-08-20", "2014-08-24", 5),
    ]


def test_oil_gained_per_unit_of_water_injected_falls_after_2008(days):
    efficiency = field.injection_efficiency(days)
    assert efficiency.loc[2008] == pytest.approx(0.73, abs=0.01)
    assert efficiency.loc[2012:2016].between(0.15, 0.27).all()


def test_well_rate_against_cumulative_uses_hours_on_stream(days):
    curve = field.well_rate_vs_cumulative(days)
    f12 = curve[(curve["well"] == "F-12") & (curve["month"] == pd.Period("2015-01"))].iloc[0]
    assert f12["oil_rate"] == pytest.approx(862.4, abs=0.1)
    assert set(curve["well"]) == {"F-1 C", "F-11", "F-12", "F-14", "F-15 D", "F-5"}
    assert (curve["hours"] >= field.MIN_HOURS_FOR_RATE).all()
    assert curve.groupby("well")["cum_oil"].apply(lambda s: s.is_monotonic_increasing).all()


def test_headline_for_the_full_record_describes_august_2016(days):
    h = field.headline(days, pd.Timestamp("2008-02-12"), pd.Timestamp("2016-09-17"))
    assert h.period == pd.Period("2016-08")
    assert h.oil_rate == pytest.approx(805.0, abs=0.1)
    assert h.water_cut == pytest.approx(80.2, abs=0.05)
    assert h.vrr == pytest.approx(1.05, abs=0.005)
    assert h.cum_vrr == pytest.approx(1.196, abs=0.0005)
    assert h.producers == ["F-11", "F-12", "F-5"]
    assert h.injectors == ["F-4"]
    assert h.cum_oil == pytest.approx(10.0285, abs=0.0001)


def test_headline_follows_the_selected_range(days):
    h = field.headline(days, pd.Timestamp("2012-01-01"), pd.Timestamp("2012-12-31"))
    assert h.period == pd.Period("2012-12")
    assert h.oil_rate == pytest.approx(1498.2, abs=0.1)
    assert h.water_cut == pytest.approx(82.9, abs=0.05)
    assert h.vrr == pytest.approx(1.103, abs=0.001)
    assert h.cum_oil == pytest.approx(7.5608, abs=0.0001)


def test_headline_for_a_range_inside_one_month_uses_the_range(days):
    h = field.headline(days, pd.Timestamp("2016-09-01"), pd.Timestamp("2016-09-17"))
    assert h.period is None
    assert h.start == pd.Timestamp("2016-09-01")
    assert h.oil_rate == pytest.approx(8609 / 17, abs=0.5)
    assert h.producers == ["F-11"]


def test_daily_ratios_are_blank_on_days_with_a_negative_volume(days):
    series = field.field_series(days, monthly=False)
    negative_days = sorted(days.loc[days["negative_volume"], "date"].unique())
    assert [str(d.date()) for d in negative_days] == ["2008-04-23", "2009-03-03", "2012-08-13"]
    assert series.loc[negative_days, ["water_cut", "gor", "vrr"]].isna().all().all()
    assert series.loc[pd.Timestamp("2012-08-13"), "water"] == pytest.approx(-517.03, abs=0.01)
    assert series["water_cut"].dropna().between(0, 100).all()
    assert (series["gor"].dropna() > 0).all()
