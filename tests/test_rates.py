import numpy as np
import pandas as pd
import pytest

from volve import rates


def test_rate_scales_a_partial_day_to_24_hours():
    volume = pd.Series([180.0, 1000.0, 50.0, 10.0])
    hours = pd.Series([8.0, 24.0, 0.0, np.nan])
    result = rates.rate_per_day(volume, hours)
    assert result.iloc[0] == pytest.approx(540.0)
    assert result.iloc[1] == pytest.approx(1000.0)
    assert np.isnan(result.iloc[2])
    assert np.isnan(result.iloc[3])


def test_f11s_final_partial_day_scales_to_its_steady_rate(days):
    last = days[(days["well"] == "F-11") & (days["date"] == "2016-09-17")].iloc[0]
    assert last["hours_state"] == "partial"
    assert last["oil"] == pytest.approx(180, abs=1)
    assert 500 <= last["oil_rate"] <= 545
    steady = days[
        (days["well"] == "F-11") & days["date"].between("2016-09-01", "2016-09-16") & (days["hours_state"] == "full")
    ]
    assert len(steady) >= 10
    assert steady["oil_rate"].between(495, 545).all()


def test_september_2016_is_one_producer_over_17_days(days):
    sept = days[
        (days["date"].dt.to_period("M") == pd.Period("2016-09")) & (days["flow"] == "production") & (days["hours"] > 0)
    ]
    assert set(sept["well"]) == {"F-11"}
    assert sept["date"].nunique() == 17
    assert sept["oil"].sum() == pytest.approx(8609, abs=1)


def test_last_complete_month_is_august_2016(days):
    assert rates.last_complete_month(days) == pd.Period("2016-08")


def test_august_2016_averaged_805_sm3_of_oil_per_day(days):
    average = rates.monthly_average_rate(days, "oil")
    assert average.loc[pd.Period("2016-08")] == pytest.approx(805, abs=1)


def test_monthly_average_rate_divides_by_calendar_days(days):
    totals = rates.monthly_totals(days, "oil")
    average = rates.monthly_average_rate(days, "oil")
    assert average.loc[pd.Period("2012-02")] == pytest.approx(totals.loc[pd.Period("2012-02")] / 29)
    assert average.loc[pd.Period("2012-09")] == pytest.approx(2669 / 30, abs=0.1)


def test_monthly_average_rate_can_be_limited_to_some_wells(days):
    average = rates.monthly_average_rate(days, "oil", wells=["F-11"])
    assert average.loc[pd.Period("2016-09")] == pytest.approx(8609 / 30, abs=0.1)
