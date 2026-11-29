"""Shared checks on built Plotly figures."""

import numpy as np


def plotted_values(fig, axis_ref):
    """Every numeric value drawn against one y-axis, with stacked areas summed as they are drawn."""
    values, stacks = [], {}
    for trace in fig.data:
        if (trace.yaxis or "y") != axis_ref or trace.y is None or trace.type == "heatmap":
            continue
        if getattr(trace, "orientation", None) == "h":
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


def check_room_around_data(fig) -> int:
    """Assert every numeric y-axis has a fixed range that clears its data. Returns the number of axes checked."""
    checked = 0
    for axis in fig.select_yaxes():
        ref = "y" + axis.plotly_name.removeprefix("yaxis")
        values = plotted_values(fig, ref)
        if not values.size or values.max() <= 0:
            continue
        assert axis.range is not None, f"{axis.title.text}: no fixed range"
        low, high = axis.range
        if axis.type == "log":
            values = np.log10(values[values > 0])
        span = high - low
        assert values.min() >= low, f"{axis.title.text}: data below the axis"
        assert (high - values.max()) / span >= 0.03, f"{axis.title.text}: data touches the top"
        checked += 1
    return checked
