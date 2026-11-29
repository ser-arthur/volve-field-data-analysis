import pandas as pd
import pytest

from volve import events


def _f12(days, start, end):
    return days[(days["well"] == "F-12") & days["date"].between(start, end)].set_index("date")


def test_f12_may_2008_water_is_ruled_out_by_its_instruments(days):
    event = next(e for e in events.EVENTS if e.kind == events.SUSPECT_VOLUME)
    window = _f12(days, event.start - pd.Timedelta(days=3), event.end + pd.Timedelta(days=3))
    inside = window.loc[event.start : event.end]
    outside = window.drop(inside.index)
    assert len(inside) == 2 and len(outside) == 6
    assert inside["water"].round(0).tolist() == [8020, 8020]
    assert outside["water"].max() < 30
    assert window["choke"].max() - window["choke"].min() < 0.5
    assert window["whp"].max() - window["whp"].min() < 0.3


def test_f12_shut_in_and_change_in_december_2014(days):
    event = next(e for e in events.EVENTS if e.kind == events.CHANGE)
    shut = _f12(days, event.start, event.end)
    assert len(shut) == 32
    assert (shut["hours"].fillna(0) == 0).all()
    before = _f12(days, "2014-11-01", "2014-11-29")
    after = _f12(days, "2015-01-01", "2015-01-31")
    cut = lambda f: 100 * f["water"].sum() / (f["water"].sum() + f["oil"].sum())  # noqa: E731
    assert cut(before) == pytest.approx(96.2, abs=0.05)
    assert cut(after) == pytest.approx(31.1, abs=0.05)
    assert before["hours"].iloc[-1] > 0 and after["hours"].iloc[0] > 0


def test_events_are_picked_by_well_and_range():
    assert len(events.for_well("F-12", pd.Timestamp("2008-02-12"), pd.Timestamp("2016-09-17"))) == 2
    assert len(events.for_well("F-12", pd.Timestamp("2012-01-01"), pd.Timestamp("2012-12-31"))) == 0
    assert events.for_well("F-14", pd.Timestamp("2008-02-12"), pd.Timestamp("2016-09-17")) == []
