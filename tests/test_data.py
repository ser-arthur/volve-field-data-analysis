import pandas as pd
import pytest

from volve import data

WELLS = ["F-1 C", "F-11", "F-12", "F-14", "F-15 D", "F-4", "F-5"]


def test_daily_sheet_has_15634_rows_across_seven_wells(daily):
    assert len(daily) == 15634
    assert sorted(daily["well"].unique()) == sorted(WELLS)


def test_no_well_has_two_rows_on_one_date(daily):
    assert not daily.duplicated(["well", "date"]).any()


def test_rows_with_zero_or_blank_hours_are_kept(daily):
    assert daily["hours"].isna().sum() == 285
    assert (daily["hours"] == 0).sum() > 0


def test_field_totals_over_the_whole_record(daily):
    totals = daily[data.VOLUMES].sum()
    assert totals["oil"] == pytest.approx(10_037_000, rel=1e-3)
    assert totals["gas"] == pytest.approx(1_475_370_000, rel=1e-3)
    assert totals["water"] == pytest.approx(15_319_000, rel=1e-3)
    assert totals["wi"] == pytest.approx(30_330_000, rel=1e-3)


def test_daily_volumes_summed_by_well_and_month_match_the_monthly_sheet(daily, monthly):
    by_month = (
        daily.assign(year=daily["date"].dt.year, month=daily["date"].dt.month)
        .groupby(["well", "year", "month"])[["hours", "oil", "gas", "water", "wi"]]
        .sum()
    )
    sheet = monthly.set_index(["well", "year", "month"])[["hours", "oil", "gas", "water", "wi"]].fillna(0)
    assert len(sheet) == 521
    assert sheet.index.isin(by_month.index).all()
    matched = by_month.loc[sheet.index]
    for column in ["hours", "oil", "gas", "water", "wi"]:
        assert (matched[column] - sheet[column]).abs().max() < 0.5, column


def test_daily_months_left_off_the_monthly_sheet_are_f14_before_start_up_and_empty(daily, monthly):
    by_month = (
        daily.assign(year=daily["date"].dt.year, month=daily["date"].dt.month)
        .groupby(["well", "year", "month"])[["hours", "oil", "gas", "water", "wi"]]
        .sum()
    )
    sheet_keys = set(monthly.set_index(["well", "year", "month"]).index)
    extra = by_month[[key not in sheet_keys for key in by_month.index]]
    assert [f"{w} {y}-{m:02d}" for w, y, m in extra.index] == [
        "F-14 2008-02",
        "F-14 2008-03",
        "F-14 2008-04",
        "F-14 2008-05",
        "F-14 2008-06",
    ]
    assert (extra == 0).all().all()


@pytest.mark.parametrize(
    "month, column, expected",
    [
        ("2012-08", "oil", 21_688),
        ("2012-09", "oil", 2_669),
        ("2012-08", "wi", 124_146),
        ("2012-09", "wi", 14_092),
    ],
)
def test_figures_match_statoils_2012_annual_report_for_volve(daily, month, column, expected):
    total = daily.loc[daily["date"].dt.to_period("M") == pd.Period(month), column].sum()
    assert total == pytest.approx(expected, abs=5)


def test_2012_injection_matches_statoils_annual_report(daily):
    total = daily.loc[daily["date"].dt.year == 2012, "wi"].sum()
    assert total == pytest.approx(2_980_000, rel=0.005)
