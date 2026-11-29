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
