import pandas as pd
import pytest

from volve import pressure


@pytest.fixture(scope="module")
def shut_in(days):
    return pressure.shut_in_readings(days)


def test_shut_in_readings_need_zero_hours_and_a_working_gauge(shut_in, days):
    joined = shut_in.merge(days, on=["well", "date"], suffixes=("", "_day"))
    assert len(joined) == len(shut_in) > 500
    assert (joined["hours_state"] == "zero").all()
    assert (joined["gauge"] == "live").all()


def test_cold_readings_from_well_kills_are_left_out(shut_in):
    f14 = shut_in[(shut_in["well"] == "F-14") & (shut_in["date"] >= "2016-07-30")]
    f15 = shut_in[(shut_in["well"] == "F-15 D") & (shut_in["date"] >= "2016-07-10")]
    assert f14.empty
    assert f15.empty


def test_f14_final_build_up_before_the_kill_is_kept(shut_in):
    f14 = shut_in[(shut_in["well"] == "F-14") & shut_in["date"].between("2016-07-14", "2016-07-29")]
    assert len(f14) == 16
    assert f14["dhp"].between(296, 300).all()


def test_f14_held_294_bar_through_the_2012_shutdown(shut_in):
    held = shut_in[
        (shut_in["well"] == "F-14") & shut_in["date"].between("2012-08-15", "2012-09-01") & shut_in["stabilised"]
    ]
    assert len(held) >= 10
    assert held["dhp"].between(293.5, 296.0).all()


def test_slow_build_ups_never_count_as_stabilised(shut_in):
    f15 = shut_in[(shut_in["well"] == "F-15 D") & shut_in["date"].between("2014-11-26", "2014-12-31")]
    assert len(f15) == 36
    assert f15["dhp"].iloc[-1] - f15["dhp"].iloc[0] > 60
    assert not f15["stabilised"].iloc[:20].any()


def test_latest_stabilised_shut_in_pressure(shut_in):
    latest = pressure.latest_stabilised(shut_in)
    assert latest["well"] == "F-14"
    assert latest["date"] == pd.Timestamp("2016-07-29")
    assert latest["dhp"] == pytest.approx(299.5, abs=0.1)


def test_latest_stabilised_before_a_date(shut_in):
    latest = pressure.latest_stabilised(shut_in, until=pd.Timestamp("2012-12-31"))
    assert latest["well"] == "F-14"
    assert latest["date"] == pd.Timestamp("2012-09-27")
    assert latest["dhp"] == pytest.approx(303.1, abs=0.1)


@pytest.fixture(scope="module")
def periods(days, shut_in):
    return pressure.shut_in_periods(days, shut_in)


def test_shut_in_periods_with_five_or_more_readings(periods):
    long = periods[periods["readings"] >= 5]
    assert len(long) == 29
    assert long.groupby("well").size().to_dict() == {"F-1 C": 16, "F-11": 1, "F-12": 1, "F-14": 5, "F-15 D": 6}


def test_f15d_still_building_after_36_days_from_november_2014(days, shut_in, periods):
    period = periods[(periods["well"] == "F-15 D") & (periods["start"] == pd.Timestamp("2014-11-26"))].iloc[0]
    assert period["days"] == period["readings"] == 36
    curve = pressure.build_up(shut_in, period)
    assert curve["day"].tolist() == list(range(0, 37))
    assert curve["dhp"].iloc[0] == pytest.approx(200.7, abs=0.05)
    assert curve["dhp"].iloc[1] == pytest.approx(242.8, abs=0.05)
    assert curve["dhp"].iloc[-1] == pytest.approx(305.9, abs=0.05)
    assert curve["dhp"].iloc[-1] - curve["dhp"].iloc[-2] > 0.5


def test_f1c_from_224_to_298_bar_over_27_days_from_august_2015(periods):
    period = periods[(periods["well"] == "F-1 C") & (periods["start"] == pd.Timestamp("2015-08-08"))].iloc[0]
    assert (period["days"], period["last_day"]) == (27, 27)
    assert (round(period["first"], 1), round(period["last"], 1)) == (224.1, 297.7)


def test_build_up_speed_separates_the_wells(periods, shut_in):
    speed = pressure.build_up_speed(periods, shut_in).set_index("well")
    assert speed["day_2_change"].round(2).to_dict() == {
        "F-1 C": 5.28,
        "F-11": 6.32,
        "F-12": 0.34,
        "F-14": 0.37,
        "F-15 D": 8.99,
    }
    assert speed["day_3_change"].round(2).to_dict() == {
        "F-1 C": 4.61,
        "F-11": 2.32,
        "F-12": 0.28,
        "F-14": 0.31,
        "F-15 D": 3.55,
    }
    assert speed["periods"].to_dict() == {"F-1 C": 17, "F-11": 3, "F-12": 5, "F-14": 8, "F-15 D": 8}


def test_f14_and_f11_on_the_same_shut_in_days(shut_in):
    pairs = pressure.same_day(shut_in)
    both = pairs[(pairs["well_a"] == "F-11") & (pairs["well_b"] == "F-14")]
    assert len(both) == 6
    assert both["difference"].median() == pytest.approx(3.86, abs=0.01)
    early = both[both["date"] < "2014-01-01"]
    later = both[both["date"] >= "2014-01-01"]
    assert early["difference"].round(1).tolist() == [17.8, 19.4]
    assert later["difference"].abs().max() == pytest.approx(7.0, abs=0.05)
    f11 = shut_in[(shut_in["well"] == "F-11") & shut_in["date"].between("2013-08-01", "2013-08-02")]
    assert f11["dhp"].round(1).tolist() == [316.0, 317.6]


def test_flowing_pressure_uses_full_days_with_a_working_gauge(days):
    flowing = pressure.flowing(days)
    joined = flowing.merge(days, on=["well", "date"], suffixes=("", "_day"))
    assert (joined["hours_state"] == "full").all()
    assert (joined["gauge"] == "live").all()
    assert flowing[flowing["well"] == "F-12"]["date"].max() < pd.Timestamp("2010-10-12")


def test_f14_shut_in_pressure_before_and_after_2010(shut_in):
    f14 = shut_in[shut_in["well"] == "F-14"]
    early = f14[f14["date"] < "2010-01-01"]
    late = f14[f14["date"] >= "2010-08-01"]
    assert (len(early), round(early["dhp"].min(), 1), round(early["dhp"].max(), 1)) == (20, 255.6, 270.5)
    assert (len(late), round(late["dhp"].min(), 1), round(late["dhp"].max(), 1)) == (96, 290.9, 303.1)
    assert late["date"].min() == pd.Timestamp("2010-08-17")
    between = f14[(f14["date"] >= "2010-01-01") & (f14["date"] < "2010-08-01")]
    assert between["date"].tolist() == [pd.Timestamp("2010-04-01")]
