import pandas as pd
import pytest

from volve import states

PRODUCERS = ["F-1 C", "F-11", "F-12", "F-14", "F-15 D"]


def rows(days):
    return days[days["has_row"]]


def test_every_row_of_the_sheet_survives_classification(daily, days):
    assert rows(days).shape[0] == len(daily)


def test_calendar_has_one_entry_per_well_and_day(days):
    assert not days.duplicated(["well", "date"]).any()


def test_25_hour_days_fall_on_five_last_sundays_of_october_and_count_as_full(days):
    long_days = rows(days)[rows(days)["hours"] > 24]
    assert len(long_days) == 20
    dates = sorted(long_days["date"].dt.date.unique())
    assert [str(d) for d in dates] == ["2008-10-26", "2009-10-25", "2010-10-31", "2013-10-27", "2014-10-26"]
    assert (long_days["hours_state"] == "full").all()


def test_23_hour_spring_clock_change_days_count_as_full(days):
    spring = rows(days)[(rows(days)["date"] == "2016-03-27") & (rows(days)["hours"] == 23)]
    assert len(spring) == 6
    assert (spring["hours_state"] == "full").all()
    ordinary = rows(days)[(rows(days)["date"] == "2009-12-13") & (rows(days)["hours"].between(22.9, 23.1))]
    assert len(ordinary) >= 1
    assert (ordinary["hours_state"] == "partial").all()


def test_blank_hour_rows_hold_nothing_and_belong_to_the_injectors(days):
    blank = days[days["hours_state"] == "blank"]
    assert len(blank) == 285
    assert blank["well"].value_counts().to_dict() == {"F-4": 152, "F-5": 133}
    assert blank[["oil", "gas", "water", "wi", "dhp", "whp", "choke"]].isna().all().all()


def test_roles_follow_the_operators_flow_kind(days):
    f5 = rows(days)[rows(days)["well"] == "F-5"]
    producing = f5[f5["role"] == "producer"]
    assert producing["date"].min() == pd.Timestamp("2016-04-11")
    assert (f5.loc[f5["oil"] > 0, "role"] == "producer").all()
    assert (f5.loc[f5["wi"] > 0, "role"] == "injector").all()
    assert set(rows(days).loc[rows(days)["well"] == "F-4", "role"]) == {"injector"}


def test_no_row_carries_both_production_and_injection(days):
    assert not ((days["flow"] == "production") & (days["wi"] > 0)).any()


def test_volume_booked_against_zero_hours_is_flagged_on_34_rows(days):
    flagged = days[days["volume_without_hours"]]
    assert flagged["well"].value_counts().to_dict() == {"F-4": 18, "F-5": 13, "F-11": 1, "F-12": 1, "F-14": 1}


def test_hours_on_stream_with_no_volume_are_flagged_on_16_rows(days):
    flagged = days[days["hours_without_volume"]]
    assert flagged["well"].value_counts().to_dict() == {
        "F-1 C": 8,
        "F-15 D": 2,
        "F-4": 2,
        "F-5": 2,
        "F-12": 1,
        "F-14": 1,
    }


def test_f1c_flowed_with_no_volume_booked_on_24_november_2014(days):
    row = days[(days["well"] == "F-1 C") & (days["date"] == "2014-11-24")].iloc[0]
    assert row["hours_without_volume"]
    assert row["hours"] == pytest.approx(15.78, abs=0.01)
    assert row["choke"] == pytest.approx(26.5, abs=0.1)
    assert row["dhp"] < 235


def test_f11_production_day_booked_against_zero_hours(days):
    row = days[(days["well"] == "F-11") & (days["date"] == "2015-01-17")].iloc[0]
    assert row["volume_without_hours"]
    assert row["oil"] == pytest.approx(1027, abs=1)


def test_negative_water_is_flagged_on_four_days(days):
    flagged = days[days["negative_volume"]]
    found = {(r.well, str(r.date.date())) for r in flagged.itertuples()}
    assert found == {("F-12", "2012-08-13"), ("F-14", "2012-08-13"), ("F-12", "2008-04-23"), ("F-14", "2009-03-03")}


def test_f12_and_f14_have_no_row_on_the_same_85_dates(days):
    f12 = set(days.loc[(days["well"] == "F-12") & (days["hours_state"] == "no_row"), "date"])
    f14 = set(days.loc[(days["well"] == "F-14") & (days["hours_state"] == "no_row"), "date"])
    assert len(f12) == 85
    assert f12 == f14


def test_missing_producer_rows_are_days_when_no_producer_produced(days):
    missing = days[(days["hours_state"] == "no_row") & days["well"].isin(PRODUCERS)]
    assert missing["well"].value_counts().to_dict() == {"F-12": 85, "F-14": 85, "F-11": 3, "F-15 D": 2}
    assert set(missing["no_row_context"]) <= {"field_down", "injection_only"}


def test_f12_missing_rows_split_into_71_field_down_and_14_injection_only(days):
    f12 = days[(days["well"] == "F-12") & (days["hours_state"] == "no_row")]
    assert f12["no_row_context"].value_counts().to_dict() == {"field_down": 71, "injection_only": 14}


def test_f4_missing_rows_all_fall_after_the_field_stopped(days):
    f4 = days[(days["well"] == "F-4") & (days["hours_state"] == "no_row")]
    assert len(f4) == 53
    assert f4["date"].min() >= pd.Timestamp("2016-10-01")
    assert (f4["no_row_context"] == "field_down").all()


def test_f12_gauge_failed_on_12_october_2010_and_never_recovered(days):
    f12 = rows(days)[rows(days)["well"] == "F-12"]
    failed = f12[f12["gauge"] == "failed"]
    assert failed["date"].min() == pd.Timestamp("2010-10-12")
    assert (f12.loc[f12["date"] >= "2010-10-12", "gauge"].isin(["failed", "missing"])).all()
    assert (failed["hours"] > 0).sum() == 1907


def test_f12_tubing_pressure_drop_after_the_failure_is_the_wellhead_pressure(days):
    f12 = rows(days)[
        (rows(days)["well"] == "F-12") & (rows(days)["gauge"] == "failed") & rows(days)["dp_tubing"].notna()
    ]
    assert len(f12) > 1900
    assert (f12["dp_tubing"] - f12["whp"]).abs().max() < 0.01
    assert (f12["dp_tubing_state"] == "from_failed_gauge").all()


def test_f12_tubing_pressure_drop_before_the_failure_is_downhole_minus_wellhead(days):
    f12 = rows(days)[(rows(days)["well"] == "F-12") & (rows(days)["gauge"] == "live") & rows(days)["dp_tubing"].notna()]
    assert len(f12) > 800
    assert (f12["dp_tubing"] - (f12["dhp"] - f12["whp"])).abs().max() < 0.01
    assert (f12["dp_tubing_state"] == "valid").all()


def test_f14_gauge_drops_out_on_15_producing_days_and_recovers(days):
    f14 = rows(days)[rows(days)["well"] == "F-14"]
    out = f14[(f14["gauge"] == "dropout") & (f14["hours"] > 0)]
    assert len(out) == 15
    assert out["date"].dt.to_period("M").astype(str).value_counts().to_dict() == {
        "2009-04": 6,
        "2010-02": 8,
        "2013-09": 1,
    }


def test_readings_before_first_production_are_commissioning(days):
    early = rows(days)[rows(days)["gauge"] == "commissioning"]
    assert early["well"].value_counts().to_dict() == {"F-14": 151, "F-11": 13, "F-1 C": 12, "F-15 D": 4}
    on_stream = early[early["hours"] > 0]
    assert [(r.well, str(r.date.date())) for r in on_stream.itertuples()] == [("F-1 C", "2014-04-21")]
    assert on_stream["flow"].eq("none").all()
    f14 = rows(days)[rows(days)["well"] == "F-14"]
    assert f14.loc[f14["gauge"] == "commissioning", "date"].max() == pd.Timestamp("2008-07-12")


def test_f14_commissioning_readings_include_part_day_averages(days):
    f14 = rows(days)[(rows(days)["well"] == "F-14") & (rows(days)["date"].between("2008-05-20", "2008-05-21"))]
    ratio_p = f14["dhp"].iloc[0] / f14["dhp"].iloc[1]
    ratio_t = f14["dht"].iloc[0] / f14["dht"].iloc[1]
    assert ratio_p == pytest.approx(0.490, abs=0.001)
    assert ratio_t == pytest.approx(ratio_p, abs=0.001)
    assert (f14["dht"] < 50).all()


def test_f5_never_records_a_downhole_gauge_but_does_record_wellhead_while_producing(days):
    f5 = rows(days)[rows(days)["well"] == "F-5"]
    assert (f5["gauge"] == "absent").all()
    assert f5.loc[f5["role"] == "injector", "whp"].isna().all()
    assert f5.loc[(f5["role"] == "producer") & (f5["hours"] > 0), "whp"].notna().all()


def test_only_f12_and_f14_have_gauges_that_fail_for_good(days):
    failed = rows(days)[rows(days)["gauge"] == "failed"]
    first = failed.groupby("well")["date"].min()
    assert first.to_dict() == {"F-12": pd.Timestamp("2010-10-12"), "F-14": pd.Timestamp("2016-08-02")}


def test_partial_outage_rules_find_39_days_in_service(days):
    found = days[days["gauge"] == "partial_outage"]
    assert len(found) == 39
    assert found["well"].value_counts().to_dict() == {"F-14": 27, "F-12": 7, "F-11": 3, "F-1 C": 2}
    keys = {(r.well, str(r.date.date())) for r in found.itertuples()}
    assert {("F-12", "2010-10-11"), ("F-14", "2012-09-02"), ("F-12", "2009-03-29")} <= keys


def test_a_producing_day_with_a_cold_gauge_is_a_partial_outage(days):
    gauge = days.set_index(["well", "date"])["gauge"]
    cold = [
        ("F-11", "2013-07-25"),
        ("F-12", "2008-05-20"),
        ("F-12", "2008-05-21"),
        ("F-12", "2008-06-29"),
        ("F-12", "2008-06-30"),
        ("F-14", "2013-09-27"),
        ("F-14", "2014-06-27"),
        ("F-14", "2015-09-22"),
    ]
    assert {gauge[(well, pd.Timestamp(date))] for well, date in cold} == {"partial_outage"}
    f14 = days[(days["well"] == "F-14") & days["date"].between("2014-06-27", "2014-06-28")]
    assert f14["dhp"].round(0).tolist() == [147, 261]
    assert f14["dht"].round(0).tolist() == [55, 100]


def test_live_gauges_stay_within_4_percent_of_their_usual_temperature_while_producing(days):
    live = days[(days["gauge"] == "live") & (days["flow"] == "production") & (days["hours"] > 0)]
    share = live["dht"] / live.groupby("well")["dht"].transform("median")
    assert share.min() > 0.96


def test_a_gauge_coming_back_part_way_through_a_day_is_a_partial_outage(days):
    f14 = days[(days["well"] == "F-14") & days["date"].between("2013-09-28", "2013-09-30")].set_index("date")
    assert f14["gauge"].tolist() == ["dropout", "partial_outage", "live"]
    ratio_p = f14["dhp"].iloc[1] / f14["dhp"].iloc[2]
    ratio_t = f14["dht"].iloc[1] / f14["dht"].iloc[2]
    assert ratio_p == pytest.approx(0.547, abs=0.001)
    assert ratio_t == pytest.approx(ratio_p, abs=0.001)
    f11_first_day = days[(days["well"] == "F-11") & (days["date"] == "2013-07-24")].iloc[0]
    assert f11_first_day["gauge"] == "partial_outage"
    assert f11_first_day["dhp"] < 2


def test_partial_outages_on_two_or_more_wells_at_once(days):
    found = days[days["gauge"] == "partial_outage"]
    shared = found.groupby("date")["well"].nunique()
    assert {str(d.date()): n for d, n in shared[shared > 1].items()} == {
        "2009-03-29": 2,
        "2009-09-02": 2,
        "2014-08-28": 2,
        "2015-08-29": 3,
    }


def test_pressure_held_at_one_value_for_three_or_more_days_is_frozen(days):
    frozen = days[days["gauge"] == "frozen"]
    assert len(frozen) == 94
    assert frozen["well"].value_counts().to_dict() == {"F-15 D": 69, "F-12": 8, "F-14": 7, "F-1 C": 5, "F-11": 5}


def test_f15d_reading_froze_at_345_91_bar_after_july_2016(days):
    f15 = rows(days)[(rows(days)["well"] == "F-15 D") & (rows(days)["date"] >= "2016-07-13")]
    held = f15[f15["gauge"] == "frozen"]
    assert len(held) == 64
    assert (held["dhp"].round(2) == 345.91).all()
    assert f15.loc[f15["date"] == "2016-07-13", "gauge"].item() == "live"


def test_every_working_gauge_froze_on_the_same_days_in_august_2014_and_january_2015(days):
    frozen = days[days["gauge"] == "frozen"]
    per_day = frozen.groupby("date")["well"].nunique()
    shared = sorted(str(d.date()) for d in per_day[per_day >= 4].index)
    assert shared == ["2014-08-22", "2014-08-23", "2014-08-24", "2015-01-18", "2015-01-19"]
    wells = set(frozen.loc[frozen["date"].isin(pd.to_datetime(shared)), "well"])
    assert wells == {"F-1 C", "F-11", "F-14", "F-15 D"}


def test_single_repeated_readings_are_not_frozen(days):
    f14 = rows(days)[(rows(days)["well"] == "F-14") & (rows(days)["date"] == "2009-01-18")].iloc[0]
    assert f14["gauge"] == "live"


def test_716_shut_in_days_have_a_working_downhole_gauge(days):
    shut = rows(days)[(rows(days)["hours_state"] == "zero") & (rows(days)["dhp"] > 0)]
    assert len(shut) == 716
    assert shut["well"].value_counts().to_dict() == {"F-1 C": 303, "F-15 D": 209, "F-14": 147, "F-12": 30, "F-11": 27}


def test_injector_f4_never_records_a_downhole_gauge(days):
    f4 = rows(days)[rows(days)["well"] == "F-4"]
    assert (f4["gauge"] == "absent").all()


def test_every_well_day_has_a_known_state(days):
    assert set(days["hours_state"]) <= set(states.HOURS_STATES)
    assert set(days["flow"]) <= set(states.FLOWS)
    assert set(days["gauge"].dropna()) <= set(states.GAUGE_STATES)
    assert days.loc[days["has_row"], "gauge"].notna().all()
