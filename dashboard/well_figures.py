"""Plotly figures for single wells, the well comparison and the reservoir pressure.

Production and ratio charts reuse the field charts in dashboard.figures, given a
well's own series and stops. The charts here are the ones the field has no version of.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from dashboard import style
from dashboard.figures import (
    HEADROOM,
    LEGEND,
    LOG_TICKS,
    MARGIN,
    TIME_LAYOUT,
    WELL_STOP_LABEL,
    _finish,
    _log_padded,
    _padded,
    _stop_bands,
    _swatch,
    _to_top,
)
from volve import events as volve_events

WATER_CUT_RANGE = [0, 100 * (1 + HEADROOM)]
WATER_CUT_TICKS = [0, 20, 40, 60, 80, 100]

PART_DAY_SHARE = 0.6
SHUT_IN_CELL = "#252A33"


def _well_colour(well: str) -> str:
    return style.WELLS.get(well, style.INJECTION)


def water_cut_against_cumulative(series: pd.DataFrame, well: str, events: list[volve_events.Event]) -> go.Figure:
    """Water cut against the well's cumulative oil, with the well's events marked on the curve."""
    points = series.dropna(subset=["water_cut"])
    fig = go.Figure(
        go.Scatter(
            x=points["cum_oil"],
            y=points["water_cut"],
            mode="lines+markers",
            name=well,
            line=dict(color=_well_colour(well), width=1.5),
            marker=dict(size=4),
            customdata=points.index.strftime("%d %b %Y"),
            hovertemplate="%{customdata}<br>Cumulative oil %{x:.2f} million Sm³<br>Water cut %{y:.1f}%<extra></extra>",
        )
    )
    marked_x, marked_y, marked_text = [], [], []
    for event in events:
        if event.kind == volve_events.SUSPECT_VOLUME:
            first = event.start if event.start in points.index else event.start.to_period("M").start_time
            hit = points[(points.index <= event.end) & (points.index >= first)]
        else:
            hit = points[points.index > event.end].head(1)
        for date, row in hit.iterrows():
            marked_x.append(row["cum_oil"])
            marked_y.append(row["water_cut"])
            marked_text.append(f"{date:%d %b %Y}: {event.label}")
    if marked_x:
        fig.add_trace(
            go.Scatter(
                x=marked_x,
                y=marked_y,
                mode="markers",
                name="Event on this well",
                marker=dict(symbol="diamond-open", size=13, color=style.EVENT, line=dict(width=2)),
                customdata=marked_text,
                hovertemplate="%{customdata}<extra></extra>",
            )
        )
    fig.update_layout(
        height=420,
        margin=MARGIN,
        legend=LEGEND,
        showlegend=bool(marked_x),
        xaxis_title="Well's cumulative oil (million Sm³)",
        yaxis_title="Water cut (%)",
        xaxis_range=_padded(points["cum_oil"], share=0.03),
        yaxis=dict(range=WATER_CUT_RANGE, tickvals=WATER_CUT_TICKS),
    )
    return _finish(fig)


def well_pressure(
    flowing: pd.DataFrame,
    shut_in: pd.DataFrame,
    hours: pd.Series,
    failed_from: pd.Timestamp | None,
    well: str,
    start: pd.Timestamp,
    end: pd.Timestamp,
) -> go.Figure:
    """Daily downhole pressure, flowing and shut in, over daily hours on stream."""
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.06, row_heights=[0.7, 0.3])
    daily = flowing.set_index("date")["dhp"].reindex(pd.date_range(start, end, freq="D"))
    fig.add_trace(
        go.Scatter(
            x=daily.index,
            y=daily.values,
            mode="lines",
            name="Flowing all day",
            line=dict(color=_well_colour(well), width=1.2),
            connectgaps=False,
            hovertemplate="Flowing: %{y:.1f} bar<extra></extra>",
        ),
        row=1,
        col=1,
    )
    for stable, name, symbol in [
        (True, "Shut in, stabilised", "circle"),
        (False, "Shut in, still changing", "circle-open"),
    ]:
        points = shut_in[shut_in["stabilised"] == stable]
        fig.add_trace(
            go.Scatter(
                x=points["date"],
                y=points["dhp"],
                mode="markers",
                name=name,
                marker=dict(symbol=symbol, size=6, color=style.SHUT_IN, line=dict(width=1.2)),
                hovertemplate=f"{name}: %{{y:.1f}} bar<extra></extra>",
            ),
            row=1,
            col=1,
        )
    fig.add_trace(
        go.Bar(
            x=hours.index,
            y=hours.values,
            name="Hours on stream",
            marker=dict(color=style.REFERENCE),
            hovertemplate="%{y:.1f} hours on stream<extra></extra>",
        ),
        row=2,
        col=1,
    )
    if failed_from is not None and failed_from <= end:
        fig.add_vrect(
            x0=max(failed_from, start), x1=end, fillcolor=style.FAILED_FILL, line_width=0, layer="below", row=1, col=1
        )
        _swatch(fig, "Gauge failed, no reading", style.FAILED_FILL.replace("0.12", "0.6"), row=1)
    pressures = pd.concat([flowing["dhp"], shut_in["dhp"]])
    fig.update_yaxes(title_text="Downhole pressure (bar)", range=_padded(pressures), row=1, col=1)
    fig.update_yaxes(title_text="Hours", range=[0, 25 * (1 + HEADROOM)], tickvals=[0, 12, 24], row=2, col=1)
    fig.update_xaxes(range=[start, end + pd.Timedelta(days=1)])
    fig.update_layout(height=520, bargap=0, **TIME_LAYOUT)
    return _finish(fig)


def injection(
    series: pd.DataFrame, stops: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp, monthly: bool
) -> go.Figure:
    """Injection rate over hours on stream (daily) or the share of hours on stream (monthly)."""
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.06, row_heights=[0.7, 0.3])
    fig.add_trace(
        go.Scatter(
            x=series.index,
            y=series["wi"],
            name="Water injected",
            fill="tozeroy",
            line=dict(color=style.INJECTION, width=1.2),
            hovertemplate="Injected: %{y:,.0f} Sm³/d<extra></extra>",
        ),
        row=1,
        col=1,
    )
    if monthly:
        uptime = 100 * series["hours"] / (24 * series["days"])
        lower = go.Bar(
            x=series.index,
            y=uptime,
            name="Hours on stream (% of the month)",
            marker=dict(color=style.REFERENCE),
            hovertemplate="%{y:.0f}% of hours on stream<extra></extra>",
        )
        lower_axis = dict(title_text="Uptime (%)", range=[0, 100 * (1 + HEADROOM)], tickvals=[0, 50, 100])
    else:
        lower = go.Bar(
            x=series.index,
            y=series["hours"],
            name="Hours on stream",
            marker=dict(color=style.REFERENCE),
            hovertemplate="%{y:.1f} hours on stream<extra></extra>",
        )
        lower_axis = dict(title_text="Hours", range=[0, 25 * (1 + HEADROOM)], tickvals=[0, 12, 24])
    fig.add_trace(lower, row=2, col=1)
    _stop_bands(fig, stops, start, end, subplots=True, label=WELL_STOP_LABEL)
    unit = "Sm³/d, monthly average" if monthly else "Sm³/d"
    fig.update_yaxes(title_text=f"Water injected ({unit})", range=_to_top(series["wi"]), row=1, col=1)
    fig.update_yaxes(row=2, col=1, **lower_axis)
    fig.update_layout(height=480, bargap=0.1 if monthly else 0, **TIME_LAYOUT)
    return _finish(fig)


def lines_by_well(
    frames: dict[str, pd.Series], axis_title: str, hover: str, reference: pd.Series | None = None
) -> go.Figure:
    """One line per well on a shared time axis, in each well's colour."""
    fig = go.Figure()
    values = []
    for well, series in frames.items():
        values.append(series)
        fig.add_trace(
            go.Scatter(
                x=series.index,
                y=series.values,
                mode="lines",
                name=well,
                line=dict(color=_well_colour(well), width=1.5),
                hovertemplate=f"{well}: {hover}<extra></extra>",
            )
        )
    if reference is not None:
        values.append(reference)
        fig.add_trace(
            go.Scatter(
                x=reference.index,
                y=reference.values,
                mode="lines",
                name="Field",
                line=dict(color=style.MARKER, width=2, dash="dash"),
                hovertemplate=f"Field: {hover}<extra></extra>",
            )
        )
    is_cut = "Water cut" in axis_title
    fig.update_layout(
        height=420,
        yaxis_title=axis_title,
        yaxis=dict(range=WATER_CUT_RANGE, tickvals=WATER_CUT_TICKS) if is_cut else dict(range=_to_top(*values)),
        **TIME_LAYOUT,
    )
    return _finish(fig)


def bars_by_well(table: pd.DataFrame, column: str, axis_title: str, number: str, top: float | None = None) -> go.Figure:
    """Horizontal bars, one per well, largest at the top."""
    table = table.sort_values(column)
    fig = go.Figure(
        go.Bar(
            x=table[column],
            y=table["well"],
            orientation="h",
            marker=dict(color=[_well_colour(w) for w in table["well"]], cornerradius=4),
            text=[format(v, number) for v in table[column]],
            textposition="outside",
            textfont=dict(family=style.NUMBER_FONT, size=11),
            cliponaxis=False,
            hovertemplate="%{y}: %{x:" + number + "}<extra></extra>",
        )
    )
    upper = top if top is not None else float(table[column].max())
    fig.update_layout(
        height=60 + 44 * len(table),
        margin=dict(l=20, r=60, t=20, b=20),
        xaxis_title=axis_title,
        xaxis_range=[0, upper * 1.15] if upper > 0 else None,
        bargap=0.35,
        showlegend=False,
    )
    return _finish(fig)


def rate_while_flowing(table: pd.DataFrame) -> go.Figure:
    """Each producer's oil rate while flowing, by calendar year, on a log axis."""
    fig = go.Figure()
    for well, rows in table.groupby("well", sort=False):
        fig.add_trace(
            go.Scatter(
                x=rows["year"],
                y=rows["rate"],
                mode="lines+markers",
                name=well,
                line=dict(color=_well_colour(well), width=1.8),
                marker=dict(size=7),
                customdata=np.stack([rows["hours"], rows["oil"] / 1e3], axis=-1),
                hovertemplate=(
                    f"{well}, %{{x}}<br>%{{y:,.0f}} Sm³/d while flowing<br>"
                    "%{customdata[1]:,.0f} thousand Sm³ over %{customdata[0]:,.0f} hours<extra></extra>"
                ),
            )
        )
    years = sorted(table["year"].unique())
    fig.update_layout(
        height=420,
        margin=MARGIN,
        legend=LEGEND,
        xaxis=dict(tickvals=years, range=[years[0] - 0.4, years[-1] + 0.4] if years else None),
        yaxis=dict(
            type="log",
            title_text="Oil rate while flowing (Sm³/d, log scale)",
            tickvals=LOG_TICKS,
            ticktext=[f"{v:,}" for v in LOG_TICKS],
            range=_log_padded(table["rate"]),
        ),
    )
    return _finish(fig)


def _faded(colour: str, share: float = PART_DAY_SHARE) -> str:
    """The colour laid at `share` opacity over the page background."""
    mixed = [
        round(int(colour[i : i + 2], 16) * share + int(style.BACKGROUND[i : i + 2], 16) * (1 - share))
        for i in (1, 3, 5)
    ]
    return "#{:02X}{:02X}{:02X}".format(*mixed)


def activity(table: pd.DataFrame, rows: list[tuple[str, str]]) -> go.Figure:
    """One row per well and role in the well's colour: bright on stream all day, faded part of the day, dark shut in."""
    rows = [(label, well) for label, well in rows if label in set(table["row"])]
    kinds = ["all day", "part of the day", "shut in"]
    colours, codes = [], {}
    for label, well in rows:
        for kind in kinds:
            codes[(label, kind)] = len(colours)
            colour = _well_colour(well)
            colours.append(
                colour if kind == "all day" else _faded(colour) if kind == "part of the day" else SHUT_IN_CELL
            )
    kind = np.select(
        [table["state"].str.endswith("all day"), table["state"].str.endswith("part of the day")], kinds[:2], kinds[2]
    )
    coded = table.assign(code=[codes[key] for key in zip(table["row"], kind)])
    wide = coded.pivot(index="row", columns="date", values="code").reindex([label for label, _ in rows])
    states = coded.pivot(index="row", columns="date", values="state").reindex(wide.index)
    n = len(colours)
    scale = []
    for i, colour in enumerate(colours):
        scale += [[i / n, colour], [(i + 1) / n, colour]]
    fig = go.Figure(
        go.Heatmap(
            z=wide.to_numpy(),
            x=wide.columns,
            y=wide.index,
            zmin=-0.5,
            zmax=n - 0.5,
            colorscale=scale,
            showscale=False,
            customdata=states.fillna("outside the well's life").to_numpy(),
            hovertemplate="%{y}, %{x|%d %b %Y}: %{customdata}<extra></extra>",
            ygap=3,
        )
    )
    _swatch(fig, "Bright: on stream all day", style.SHUT_IN)
    _swatch(fig, "Faded: on stream part of the day", _faded(style.SHUT_IN))
    _swatch(fig, "Dark: shut in", SHUT_IN_CELL)
    fig.update_layout(
        height=170 + 34 * len(wide),
        margin=dict(MARGIN, t=90),
        legend=dict(LEGEND, y=1.06),
        yaxis=dict(autorange="reversed", showgrid=False),
        xaxis=dict(showgrid=False),
        plot_bgcolor="rgba(0,0,0,0)",
    )
    return _finish(fig)


def shut_in_by_well(readings: pd.DataFrame) -> go.Figure:
    """Every shut-in reading over time, coloured by well; stabilised readings filled."""
    fig = go.Figure()
    for well, colour in style.WELLS.items():
        rows = readings[readings["well"] == well]
        if rows.empty:
            continue
        fig.add_trace(
            go.Scatter(
                x=[None],
                y=[None],
                mode="markers",
                name=well,
                legendgroup=well,
                hoverinfo="skip",
                marker=dict(color=colour, size=8),
            )
        )
        fig.add_trace(
            go.Scatter(
                x=rows["date"],
                y=rows["dhp"],
                mode="markers",
                name=well,
                legendgroup=well,
                showlegend=False,
                marker=dict(
                    color=colour,
                    size=7,
                    symbol=np.where(rows["stabilised"], "circle", "circle-open"),
                    line=dict(width=1.3, color=colour),
                ),
                customdata=np.where(rows["stabilised"], "stabilised", "still changing"),
                hovertemplate=f"{well}, %{{x|%d %b %Y}}: %{{y:.1f}} bar, %{{customdata}}<extra></extra>",
            )
        )
    _key(fig)
    fig.update_layout(
        height=440,
        margin=MARGIN,
        legend=LEGEND,
        xaxis=dict(type="date"),
        yaxis=dict(title_text="Downhole pressure, shut in (bar)", range=_padded(readings["dhp"])),
    )
    return _finish(fig)


def _key(fig: go.Figure) -> None:
    """Legend entries for the two marker styles."""
    for name, symbol in [("Stabilised", "circle"), ("Still changing", "circle-open")]:
        fig.add_trace(
            go.Scatter(
                x=[None],
                y=[None],
                mode="markers",
                name=name,
                hoverinfo="skip",
                marker=dict(symbol=symbol, size=8, color=style.SHUT_IN, line=dict(width=1.3, color=style.SHUT_IN)),
            )
        )


def build_ups(curves: dict[str, tuple[str, pd.DataFrame]]) -> go.Figure:
    """Pressure against days shut in for chosen periods. Keys are labels; values are (well, curve)."""
    fig = go.Figure()
    seen: dict[str, int] = {}
    dashes = ["solid", "dot", "dash", "dashdot"]
    for label, (well, curve) in curves.items():
        dash = dashes[seen.get(well, 0) % len(dashes)]
        seen[well] = seen.get(well, 0) + 1
        fig.add_trace(
            go.Scatter(
                x=curve["day"],
                y=curve["dhp"],
                mode="lines+markers",
                name=label,
                line=dict(color=_well_colour(well), width=1.8, dash=dash),
                marker=dict(size=5),
                customdata=curve["date"].dt.strftime("%d %b %Y"),
                hovertemplate=f"{label}<br>Day %{{x}} (%{{customdata}}): %{{y:.1f}} bar<extra></extra>",
            )
        )
    all_curves = [c for _, c in curves.values()]
    days = pd.concat([c["day"] for c in all_curves]) if all_curves else pd.Series(dtype=float)
    fig.update_layout(
        height=440,
        margin=MARGIN,
        legend=LEGEND,
        xaxis=dict(title_text="Days shut in (day 0 is the last day flowing)", range=_padded(days, share=0.03)),
        yaxis=dict(
            title_text="Downhole pressure (bar)",
            range=_padded(*[c["dhp"] for c in all_curves]) if all_curves else None,
        ),
    )
    return _finish(fig)


def same_day(readings: pd.DataFrame) -> go.Figure:
    """Shut-in readings on days when two or more producers were shut in, joined by a line per day."""
    shared = readings.groupby("date").filter(lambda g: g["well"].nunique() >= 2)
    fig = go.Figure()
    spans_x, spans_y = [], []
    for date, group in shared.groupby("date"):
        spans_x += [date, date, None]
        spans_y += [group["dhp"].min(), group["dhp"].max(), None]
    fig.add_trace(
        go.Scatter(
            x=spans_x,
            y=spans_y,
            mode="lines",
            line=dict(color=style.REFERENCE, width=1),
            hoverinfo="skip",
            showlegend=False,
        )
    )
    for well, colour in style.WELLS.items():
        rows = shared[shared["well"] == well]
        if rows.empty:
            continue
        fig.add_trace(
            go.Scatter(
                x=rows["date"],
                y=rows["dhp"],
                mode="markers",
                name=well,
                marker=dict(color=colour, size=8),
                hovertemplate=f"{well}, %{{x|%d %b %Y}}: %{{y:.1f}} bar<extra></extra>",
            )
        )
    fig.update_layout(
        height=420,
        margin=MARGIN,
        legend=LEGEND,
        yaxis=dict(title_text="Downhole pressure, shut in (bar)", range=_padded(shared["dhp"])),
    )
    return _finish(fig)
