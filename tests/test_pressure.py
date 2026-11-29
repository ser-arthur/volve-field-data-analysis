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
