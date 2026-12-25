import pandas as pd
import pytest
from plotting import check_room_around_data

from dashboard import figures, style, well_figures
from volve import events, field, pressure, wells

START, END = pd.Timestamp("2008-02-12"), pd.Timestamp("2016-09-17")
RANGES = {
    "whole record": (START, END),
    "2012": (pd.Timestamp("2012-01-01"), pd.Timestamp("2012-12-31")),
    "2015": (pd.Timestamp("2015-01-01"), pd.Timestamp("2015-12-31")),
}


@pytest.fixture(scope="module")
def readings(days):
    return pressure.shut_in_readings(days)


def _window(series, start, end, monthly):
    if monthly:
        return series[((series.index + pd.offsets.MonthEnd(0)) >= start) & (series.index <= end)]
    return series.loc[start:end]


def _producer_figures(days, readings, well, monthly, start, end):
    life = wells.lives(days).set_index(["well", "role"]).loc[(well, wells.PRODUCER)]
    lo, hi = max(start, life["start"]), min(end, life["end"])
    if lo > hi:
        return []
    series = _window(wells.well_series(days, well, wells.PRODUCER, monthly), lo, hi, monthly)
    stops = wells.stops(days, well, wells.PRODUCER)
    marked = events.for_well(well, lo, hi)
    built = [
        figures.production(series, {}, None, stops, lo, hi, monthly, figures.WELL_STOP_LABEL, marked),
        figures.phase(series, field.gor_regimes(days), stops, lo, hi, figures.WELL_STOP_LABEL),
        well_figures.water_cut_against_cumulative(series, well, marked),
    ]
    flowing = pressure.flowing(days)
    flowing = flowing[(flowing["well"] == well) & flowing["date"].between(lo, hi)]
    shut = readings[(readings["well"] == well) & readings["date"].between(lo, hi)]
    if len(flowing) or len(shut):
        hours = wells.well_series(days, well, wells.PRODUCER, False).loc[lo:hi, "hours"]
        built.append(well_figures.well_pressure(flowing, shut, hours, None, well, lo, hi))
    return built


@pytest.mark.parametrize("monthly", [True, False], ids=["monthly", "daily"])
@pytest.mark.parametrize("window", list(RANGES), ids=list(RANGES))
def test_every_producer_panel_leaves_room_around_its_data(days, readings, monthly, window):
    start, end = RANGES[window]
    checked = 0
    for well in wells.wells_by_role(days)[wells.PRODUCER]:
        for fig in _producer_figures(days, readings, well, monthly, start, end):
            checked += check_room_around_data(fig)
            if fig.layout.showlegend is not False and fig.layout.legend.y is not None:
                assert fig.layout.legend.yanchor == "bottom" and fig.layout.legend.y >= 1
    assert checked > 0


@pytest.mark.parametrize("monthly", [True, False], ids=["monthly", "daily"])
def test_injector_panels_leave_room_around_their_data(days, monthly):
    for well in wells.wells_by_role(days)[wells.INJECTOR]:
        series = wells.well_series(days, well, wells.INJECTOR, monthly)
        life = wells.lives(days).set_index(["well", "role"]).loc[(well, wells.INJECTOR)]
        fig = well_figures.injection(
            series, wells.stops(days, well, wells.INJECTOR), life["start"], life["end"], monthly
        )
        assert check_room_around_data(fig) == 2


def test_comparison_and_pressure_charts_leave_room_around_their_data(days, readings):
    producers = wells.wells_by_role(days)[wells.PRODUCER]
    oil = {w: wells.well_series(days, w, wells.PRODUCER, True)["oil"] for w in producers}
    cut = {w: wells.well_series(days, w, wells.PRODUCER, True)["water_cut"] for w in producers}
    periods = pressure.shut_in_periods(days, readings)
    chosen = periods[(periods["well"] == "F-15 D") & (periods["start"] == pd.Timestamp("2014-11-26"))].iloc[0]
    built = [
        well_figures.lines_by_well(oil, "Oil rate (Sm³/d)", "%{y}"),
        well_figures.lines_by_well(cut, "Water cut (%)", "%{y}", reference=field.field_series(days, True)["water_cut"]),
        well_figures.rate_while_flowing(wells.rate_while_flowing(days, START, END)),
        well_figures.shut_in_by_well(readings),
        well_figures.build_ups({"F-15 D": ("F-15 D", pressure.build_up(readings, chosen))}),
        well_figures.same_day(readings),
    ]
    assert sum(check_room_around_data(fig) for fig in built) == 6


def test_f12_production_marks_both_events(days):
    series = wells.well_series(days, "F-12", wells.PRODUCER, True)
    marked = events.for_well("F-12", START, END)
    fig = figures.production(
        series,
        {},
        None,
        pd.DataFrame(columns=["start", "end", "days"]),
        START,
        END,
        True,
        figures.WELL_STOP_LABEL,
        marked,
    )
    trace = next(t for t in fig.data if t.name == "Event on this well")
    assert list(trace.text) == ["Water ruled out", "Shut in, water cut falls"]
    curve = well_figures.water_cut_against_cumulative(series, "F-12", marked)
    ring = next(t for t in curve.data if t.name == "Event on this well")
    assert [round(y, 1) for y in ring.y] == [11.5, 31.1]


def test_f12_suspect_water_is_marked_only_on_its_own_days_in_the_daily_view(days):
    series = wells.well_series(days, "F-12", wells.PRODUCER, False)
    curve = well_figures.water_cut_against_cumulative(series, "F-12", events.for_well("F-12", START, END)[:1])
    ring = next(t for t in curve.data if t.name == "Event on this well")
    assert [label[:11] for label in ring.customdata] == ["24 May 2008", "25 May 2008"]


def test_f12_pressure_shows_the_failed_gauge(days, readings):
    flowing = pressure.flowing(days)
    flowing = flowing[flowing["well"] == "F-12"]
    shut = readings[readings["well"] == "F-12"]
    hours = wells.well_series(days, "F-12", wells.PRODUCER, False)["hours"]
    fig = well_figures.well_pressure(flowing, shut, hours, pd.Timestamp("2010-10-12"), "F-12", START, END)
    bands = [s for s in fig.layout.shapes if s.type == "rect"]
    assert len(bands) == 1 and pd.Timestamp(bands[0].x0) == pd.Timestamp("2010-10-12")
    assert any(t.name == "Gauge failed, no reading" for t in fig.data)


def test_activity_rows_are_in_each_wells_colour(days):
    fig = well_figures.activity(wells.activity(days, START, END), wells.activity_rows(days))
    heat = fig.data[0]
    assert list(heat.y) == ["F-12", "F-14", "F-11", "F-15 D", "F-1 C", "F-5 producing", "F-4", "F-5 injecting"]
    colours = [step[1] for step in heat.colorscale[::2]]
    for i, (label, well) in enumerate(wells.activity_rows(days)):
        assert colours[3 * i] == style.WELLS[well]
        assert colours[3 * i + 2] == well_figures.SHUT_IN_CELL
    f14 = list(heat.y).index("F-14")
    shut = [c for c, s in zip(heat.z[f14], heat.customdata[f14]) if s == "shut in"]
    assert shut and set(shut) == {3 * f14 + 2}
    assert [t.name for t in fig.data[1:]] == [
        "Bright: on stream all day",
        "Faded: on stream part of the day",
        "Dark: shut in",
    ]


def test_well_colours_follow_the_well(days, readings):
    fig = well_figures.shut_in_by_well(readings)
    shown = {t.name: t.marker.color for t in fig.data if t.showlegend is not False and t.name in style.WELLS}
    assert shown == {w: c for w, c in style.WELLS.items() if w in set(readings["well"])}
    assert fig.layout.xaxis.type == "date"
    plotted = sum(len(t.x) for t in fig.data if t.showlegend is False)
    assert plotted == len(readings)
