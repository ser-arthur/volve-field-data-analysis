import numpy as np
import pandas as pd
import pytest

from dashboard import figures, style
from volve import field

START, END = pd.Timestamp("2008-02-12"), pd.Timestamp("2016-09-17")


@pytest.fixture(scope="module")
def monthly_series(days):
    return field.field_series(days, monthly=True)


@pytest.fixture(scope="module")
def stops(days):
    return field.field_stops(days, min_days=5)


def no_secondary_axes(fig):
    return not any(getattr(axis, "overlaying", None) for axis in fig.select_yaxes())


def test_deficit_shading_has_area_in_deficit_months(monthly_series, stops):
    fig = figures.voidage(monthly_series, stops, START, END, monthly=True)
    traces = {t.name: t for t in fig.data if t.name}
    withdrawn = np.asarray(traces["Withdrawn (oil + water)"].y, dtype=float)
    lower = np.asarray(traces["Withdrawn more than injected"].y, dtype=float)
    gap = withdrawn - lower
    assert np.nansum(gap) > 0
    assert int((gap > 0).sum()) == 8
    assert traces["Withdrawn more than injected"].fillpattern.shape == "/"


def test_no_chart_uses_a_second_y_axis(days, monthly_series, stops):
    arrival = field.water_arrival(days)["arrival"]
    built = [
        figures.production(monthly_series, arrival, pd.Period("2010-06"), stops, START, END, monthly=True),
        figures.voidage(monthly_series, stops, START, END, monthly=True),
        figures.phase(monthly_series, field.gor_regimes(days), stops, START, END),
        figures.cumulative_injection(field.cumulative_volumes(days)),
        figures.efficiency_by_year(field.injection_efficiency(days)),
        figures.rate_against_cumulative(field.well_rate_vs_cumulative(days)),
    ]
    assert len(built) == 6
    assert all(no_secondary_axes(fig) for fig in built)
    assert all(fig.layout.font.family == style.BODY_FONT for fig in built)
    assert all(axis.tickfont.family == style.NUMBER_FONT for fig in built for axis in fig.select_yaxes())


def test_production_marks_water_arrival_and_the_50_percent_crossing(days, monthly_series, stops):
    arrival = field.water_arrival(days)["arrival"]
    fig = figures.production(monthly_series, arrival, pd.Period("2010-06"), stops, START, END, monthly=True)
    markers = [t for t in fig.data if t.name and t.name.startswith("Water arrival")]
    assert len(markers) == 1
    assert list(markers[0].text) == ["F-14", "F-12", "F-11", "F-1 C", "F-15 D"]
    assert [a.text for a in fig.layout.annotations] == ["Field water cut 50%"]


def test_markers_outside_the_range_are_left_off(days, monthly_series, stops):
    arrival = field.water_arrival(days)["arrival"]
    start, end = pd.Timestamp("2012-01-01"), pd.Timestamp("2012-12-31")
    fig = figures.production(monthly_series.loc[start:end], arrival, pd.Period("2010-06"), stops, start, end, True)
    assert not [t for t in fig.data if t.name and t.name.startswith("Water arrival")]
    assert not fig.layout.annotations


def test_every_field_stop_in_range_is_shaded(monthly_series, stops):
    fig = figures.voidage(monthly_series, stops, START, END, monthly=True)
    bands = [s for s in fig.layout.shapes if s.type == "rect"]
    assert len(bands) == 2 * len(stops) == 12
    starts = sorted({pd.Timestamp(s.x0) for s in bands})
    assert starts == sorted(stops["start"])


def test_each_well_keeps_its_colour(days):
    fig = figures.rate_against_cumulative(field.well_rate_vs_cumulative(days))
    assert {t.name: t.line.color for t in fig.data} == style.WELLS


def _all_figures(days, monthly):
    series = field.field_series(days, monthly=monthly)
    stops = field.field_stops(days, min_days=5)
    arrival = field.water_arrival(days)["arrival"]
    return [
        figures.production(series, arrival, pd.Period("2010-06"), stops, START, END, monthly),
        figures.voidage(series, stops, START, END, monthly),
        figures.phase(series, field.gor_regimes(days), stops, START, END),
        figures.cumulative_injection(field.cumulative_volumes(days)),
        figures.efficiency_by_year(field.injection_efficiency(days)),
        figures.rate_against_cumulative(field.well_rate_vs_cumulative(days)),
    ]


@pytest.mark.parametrize("monthly", [True, False])
def test_legends_sit_above_the_plot_area(days, monthly):
    with_legends = [f for f in _all_figures(days, monthly) if f.layout.showlegend is not False]
    assert len(with_legends) == 4
    for fig in with_legends:
        assert fig.layout.legend.yanchor == "bottom"
        assert fig.layout.legend.y >= 1


def _figures_as_the_app_draws_them(days, monthly, start, end):
    """The page's six charts for one view and date range, sliced the way app.py slices them."""
    series = field.field_series(days, monthly=monthly)
    if monthly:
        series = series[((series.index + pd.offsets.MonthEnd(0)) >= start) & (series.index <= end)]
    else:
        series = series.loc[start:end]
    stops = field.field_stops(days, min_days=5)
    arrival = field.water_arrival(days)["arrival"]
    efficiency = field.injection_efficiency(days)
    curve = field.well_rate_vs_cumulative(days)
    month_start = curve["month"].dt.start_time
    return [
        figures.production(series, arrival, pd.Period("2010-06"), stops, start, end, monthly),
        figures.voidage(series, stops, start, end, monthly),
        figures.phase(series, field.gor_regimes(days), stops, start, end),
        figures.cumulative_injection(field.cumulative_volumes(days).loc[start:end]),
        figures.efficiency_by_year(efficiency[(efficiency.index >= start.year) & (efficiency.index <= end.year)]),
        figures.rate_against_cumulative(curve[(month_start >= start.to_period("M").start_time) & (month_start <= end)]),
    ]


def _plotted_values(fig, axis_ref):
    """Every value drawn against one y-axis, with stacked areas summed as they are drawn."""
    values, stacks = [], {}
    for trace in fig.data:
        if (trace.yaxis or "y") != axis_ref or trace.y is None:
            continue
        y = np.asarray([np.nan if v is None else v for v in trace.y], dtype=float)
        if getattr(trace, "stackgroup", None):
            stacks[trace.stackgroup] = stacks.get(trace.stackgroup, 0) + np.nan_to_num(y)
        else:
            values.append(y)
    values.extend(stacks.values())
    if not values:
        return np.array([])
    values = np.concatenate(values)
    return values[np.isfinite(values)]


RANGES = {
    "whole record": (START, END),
    "2012": (pd.Timestamp("2012-01-01"), pd.Timestamp("2012-12-31")),
    "inside the 2012 shutdown": (pd.Timestamp("2012-08-20"), pd.Timestamp("2012-09-20")),
    "last 17 days": (pd.Timestamp("2016-09-01"), END),
}


@pytest.mark.parametrize("monthly", [True, False], ids=["monthly", "daily"])
@pytest.mark.parametrize("window", list(RANGES), ids=list(RANGES))
def test_every_panel_leaves_room_above_and_below_its_data(days, monthly, window):
    start, end = RANGES[window]
    checked = 0
    for fig in _figures_as_the_app_draws_them(days, monthly, start, end):
        for axis in fig.select_yaxes():
            ref = "y" + axis.plotly_name.removeprefix("yaxis")
            values = _plotted_values(fig, ref)
            if not values.size or values.max() <= 0:
                continue
            assert axis.range is not None, f"{fig.layout.yaxis.title.text}: no fixed range"
            low, high = axis.range
            if axis.type == "log":
                values = np.log10(values[values > 0])
            span = high - low
            assert values.min() >= low, f"{axis.title.text}: data below the axis"
            assert (high - values.max()) / span >= 0.03, f"{axis.title.text}: data touches the top"
            checked += 1
    assert checked > 0


def test_daily_vrr_above_the_axis_is_marked_with_its_true_value(days):
    series = field.field_series(days, monthly=False)
    fig = figures.voidage(series, field.field_stops(days, min_days=5), START, END, monthly=False)
    marks = [t for t in fig.data if t.name and "off the scale" in t.name]
    assert len(marks) == 1
    assert len(marks[0].x) == 8
    assert max(marks[0].customdata) == pytest.approx(23.58, abs=0.01)
    vrr_line = next(t for t in fig.data if t.name == "VRR")
    assert max(v for v in vrr_line.y if v == v) <= figures.DAILY_VRR_TOP
    assert fig.layout.yaxis2.range[1] > figures.DAILY_VRR_TOP
