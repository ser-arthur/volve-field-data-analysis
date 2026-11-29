"""Plotly figures for the Field Overview page, and the time charts the well pages share with it.

Every chart has a single y-axis per panel. Field stops of five days or more are
shaded on every time chart.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from dashboard import style

LEGEND = dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, traceorder="normal")
MARGIN = dict(l=20, r=20, t=20, b=20)
DAILY_VRR_TOP = 4.0
TIME_LAYOUT = dict(hovermode="x unified", margin=MARGIN, legend=LEGEND)


def _finish(fig: go.Figure) -> go.Figure:
    """Body text in the body font; ticks and hover values in the number font."""
    fig.update_layout(
        font=dict(family=style.BODY_FONT),
        hoverlabel=dict(font=dict(family=style.NUMBER_FONT, size=12)),
    )
    fig.update_xaxes(tickfont=dict(family=style.NUMBER_FONT, size=11))
    fig.update_yaxes(tickfont=dict(family=style.NUMBER_FONT, size=11))
    return fig


LOG_TICKS = [50, 100, 200, 500, 1000, 2000, 5000, 10000]
HEADROOM = 0.08


def _finite(*columns) -> np.ndarray:
    values = np.concatenate([np.asarray(c, dtype=float).ravel() for c in columns])
    return values[np.isfinite(values)]


def _to_top(*columns, share: float = HEADROOM) -> list[float] | None:
    """Axis range from zero to the largest value plus a margin, so no line touches the top edge."""
    values = _finite(*columns)
    if not values.size or values.max() <= 0:
        return None
    return [0.0, float(values.max()) * (1 + share)]


def _padded(*columns, share: float = HEADROOM) -> list[float] | None:
    """Axis range around the data with a margin at both ends."""
    values = _finite(*columns)
    if not values.size:
        return None
    low, high = float(values.min()), float(values.max())
    pad = (high - low) * share or abs(high) * share or 1.0
    return [low - pad, high + pad]


def _log_padded(*columns, factor: float = 1.25) -> list[float] | None:
    """Log-axis range (in powers of ten) with a margin at both ends."""
    values = _finite(*columns)
    values = values[values > 0]
    if not values.size:
        return None
    return [float(np.log10(values.min() / factor)), float(np.log10(values.max() * factor))]


def _rate_label(monthly: bool) -> str:
    return "Sm³/d, monthly average" if monthly else "Sm³/d"


def _swatch(fig: go.Figure, name: str, colour: str, row: int | None = None) -> None:
    trace = go.Scatter(
        x=[None],
        y=[None],
        mode="markers",
        name=name,
        hoverinfo="skip",
        marker=dict(symbol="square", size=12, color=colour),
    )
    if row is None:
        fig.add_trace(trace)
    else:
        fig.add_trace(trace, row=row, col=1)


FIELD_STOP_LABEL = "Field stopped, 5+ days without production"
WELL_STOP_LABEL = "Well shut in, 5+ days"


def _stop_bands(
    fig: go.Figure,
    stops: pd.DataFrame,
    start: pd.Timestamp,
    end: pd.Timestamp,
    subplots: bool,
    label: str = FIELD_STOP_LABEL,
) -> int:
    shown = 0
    for stop in stops.itertuples():
        if stop.end < start or stop.start > end:
            continue
        x0, x1 = max(stop.start, start), min(stop.end, end) + pd.Timedelta(days=1)
        kwargs = dict(row="all", col=1) if subplots else {}
        fig.add_vrect(x0=x0, x1=x1, fillcolor=style.STOP_FILL, line_width=0, layer="below", **kwargs)
        shown += 1
    if shown:
        _swatch(fig, label, style.STOP_FILL.replace("0.14", "0.6"), 1 if subplots else None)
    return shown


def production(
    series: pd.DataFrame,
    arrivals: dict[str, pd.Period],
    crossing: pd.Period | None,
    stops: pd.DataFrame,
    start: pd.Timestamp,
    end: pd.Timestamp,
    monthly: bool,
    stop_label: str = FIELD_STOP_LABEL,
    events: list | None = None,
) -> go.Figure:
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.06, row_heights=[0.68, 0.32])
    unit = _rate_label(monthly)
    for column, name, colour in [("oil", "Oil", style.OIL), ("water", "Water", style.WATER)]:
        fig.add_trace(
            go.Scatter(
                x=series.index,
                y=series[column],
                name=name,
                stackgroup="liquid",
                line=dict(width=0.5, color=colour),
                hovertemplate=f"{name}: %{{y:,.0f}} Sm³/d<extra></extra>",
            ),
            row=1,
            col=1,
        )
    fig.add_trace(
        go.Scatter(
            x=series.index,
            y=series["gas"],
            name="Gas",
            line=dict(width=1.5, color=style.GAS),
            hovertemplate="Gas: %{y:,.0f} Sm³/d<extra></extra>",
        ),
        row=2,
        col=1,
    )

    top = float(np.nanmax(series["liquid"])) if len(series) else 0.0
    shown = {w: m for w, m in arrivals.items() if start <= m.start_time <= end}
    if shown:
        fig.add_trace(
            go.Scatter(
                x=[m.start_time for m in shown.values()],
                y=[top * 1.04] * len(shown),
                mode="markers+text",
                text=list(shown),
                textposition="top center",
                textfont=dict(size=11, color=style.MARKER),
                marker=dict(symbol="triangle-down", size=9, color=style.MARKER),
                name="Water arrival (water cut 5%, sustained)",
                customdata=[m.strftime("%b %Y") for m in shown.values()],
                hovertemplate="%{text}: water cut reached 5% in %{customdata}<extra></extra>",
            ),
            row=1,
            col=1,
        )
    if crossing is not None and start <= crossing.start_time <= end:
        fig.add_vline(
            x=crossing.start_time,
            line=dict(color=style.REFERENCE, dash="dash", width=1),
            annotation_text="Field water cut 50%",
            annotation_position="top right",
            annotation_font=dict(size=11, color=style.REFERENCE),
            row=1,
            col=1,
        )
    if events:
        fig.add_trace(
            go.Scatter(
                x=[e.start for e in events],
                y=[top * 1.04] * len(events),
                mode="markers+text",
                text=[e.tag for e in events],
                textposition="top center",
                textfont=dict(size=11, color=style.EVENT),
                marker=dict(symbol="diamond", size=9, color=style.EVENT),
                name="Event on this well",
                customdata=[e.label for e in events],
                hovertemplate="%{customdata}<extra></extra>",
            ),
            row=1,
            col=1,
        )
    _stop_bands(fig, stops, start, end, subplots=True, label=stop_label)
    fig.update_yaxes(
        title_text=f"Oil and water ({unit})", rangemode="tozero", range=[0, top * 1.15] if top else None, row=1, col=1
    )
    fig.update_yaxes(title_text=f"Gas ({unit})", range=_to_top(series["gas"]), row=2, col=1)
    fig.update_layout(height=560, **TIME_LAYOUT)
    return _finish(fig)


def voidage(
    series: pd.DataFrame, stops: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp, monthly: bool
) -> go.Figure:
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.06, row_heights=[0.62, 0.38])
    unit = _rate_label(monthly)
    injected, withdrawn = series["wi"], series["liquid"]
    upper, lower = np.maximum(injected, withdrawn), np.minimum(injected, withdrawn)
    x = series.index
    traces = [
        go.Scatter(
            x=x,
            y=withdrawn,
            name="Withdrawn (oil + water)",
            line=dict(color=style.WITHDRAWAL, width=1.5, dash="dot"),
            hovertemplate="Withdrawn: %{y:,.0f} Sm³/d<extra></extra>",
        ),
        go.Scatter(
            x=x,
            y=upper,
            fill="tonexty",
            fillcolor=style.SURPLUS_FILL,
            line=dict(width=0),
            name="Injected more than withdrawn",
            hoverinfo="skip",
        ),
        go.Scatter(x=x, y=withdrawn, line=dict(width=0), showlegend=False, hoverinfo="skip"),
        go.Scatter(
            x=x,
            y=lower,
            fill="tonexty",
            fillcolor=style.DEFICIT_FILL,
            fillpattern=dict(shape="/", fgcolor="rgba(231, 76, 60, 0.9)", size=6),
            line=dict(width=0),
            name="Withdrawn more than injected",
            hoverinfo="skip",
        ),
        go.Scatter(
            x=x,
            y=injected,
            name="Water injected",
            line=dict(color=style.INJECTION, width=1.8),
            hovertemplate="Injected: %{y:,.0f} Sm³/d<extra></extra>",
        ),
    ]
    for trace in traces:
        fig.add_trace(trace, row=1, col=1)
    vrr = series["vrr"] if monthly else series["vrr"].clip(upper=DAILY_VRR_TOP)
    fig.add_trace(
        go.Scatter(
            x=x,
            y=vrr,
            name="VRR",
            line=dict(color=style.VRR, width=1.2),
            customdata=series["vrr"],
            hovertemplate="VRR: %{customdata:.2f}<extra></extra>",
        ),
        row=2,
        col=1,
    )
    if not monthly:
        above = series[series["vrr"] > DAILY_VRR_TOP]
        if len(above):
            fig.add_trace(
                go.Scatter(
                    x=above.index,
                    y=[DAILY_VRR_TOP] * len(above),
                    mode="markers",
                    name=f"VRR above {DAILY_VRR_TOP:g}, off the scale",
                    marker=dict(symbol="triangle-up", size=8, color=style.VRR),
                    customdata=above["vrr"],
                    hovertemplate="VRR: %{customdata:.2f}, off the scale<extra></extra>",
                ),
                row=2,
                col=1,
            )
    fig.add_trace(
        go.Scatter(
            x=x,
            y=series["cum_vrr"],
            name="Cumulative VRR",
            line=dict(color=style.CUM_VRR, width=2),
            hovertemplate="Cumulative VRR: %{y:.2f}<extra></extra>",
        ),
        row=2,
        col=1,
    )
    fig.add_hline(y=1.0, line=dict(color=style.REFERENCE, dash="dash", width=1), row=2, col=1)
    _stop_bands(fig, stops, start, end, subplots=True)
    fig.update_yaxes(title_text=unit, range=_to_top(injected, withdrawn), row=1, col=1)
    fig.update_yaxes(
        title_text="VRR, surface volumes",
        range=_to_top(series["vrr"], series["cum_vrr"]) if monthly else [0, DAILY_VRR_TOP * (1 + HEADROOM)],
        row=2,
        col=1,
    )
    fig.update_layout(height=560, **TIME_LAYOUT)
    return _finish(fig)


def phase(
    series: pd.DataFrame,
    regimes: pd.DataFrame,
    stops: pd.DataFrame,
    start: pd.Timestamp,
    end: pd.Timestamp,
    stop_label: str = FIELD_STOP_LABEL,
) -> go.Figure:
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.06)
    fig.add_trace(
        go.Scatter(
            x=series.index,
            y=series["water_cut"],
            name="Water cut",
            line=dict(color=style.WATER, width=1.5),
            hovertemplate="Water cut: %{y:.1f}%<extra></extra>",
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=series.index,
            y=series["gor"],
            name="Gas-oil ratio",
            line=dict(color=style.GAS, width=1.5),
            hovertemplate="GOR: %{y:.0f} Sm³/Sm³<extra></extra>",
        ),
        row=2,
        col=1,
    )
    shaded = 0
    for regime in regimes[regimes["common_ratio"]].itertuples():
        x0, x1 = regime.start.start_time, regime.end.end_time
        if x1 < start or x0 > end:
            continue
        fig.add_vrect(
            x0=max(x0, start), x1=min(x1, end), fillcolor=style.REGIME_FILL, line_width=0, layer="below", row=2, col=1
        )
        shaded += 1
    if shaded:
        _swatch(
            fig, "Gas booked to every well with one field-wide ratio", style.REGIME_FILL.replace("0.10", "0.6"), row=2
        )
    _stop_bands(fig, stops, start, end, subplots=True, label=stop_label)
    fig.update_yaxes(
        title_text="Water cut (%)", range=[0, 100 * (1 + HEADROOM)], tickvals=[0, 20, 40, 60, 80, 100], row=1, col=1
    )
    fig.update_yaxes(title_text="GOR (Sm³/Sm³)", range=_padded(series["gor"]), row=2, col=1)
    fig.update_layout(height=520, **TIME_LAYOUT)
    return _finish(fig)


def cumulative_injection(cumulative: pd.DataFrame) -> go.Figure:
    fig = go.Figure(
        go.Scatter(
            x=cumulative["cum_wi"],
            y=cumulative["cum_oil"],
            mode="lines",
            line=dict(color=style.OIL, width=2.5),
            customdata=cumulative.index.strftime("%d %b %Y"),
            hovertemplate="%{customdata}<br>Injected: %{x:.2f} million Sm³<br>Oil: %{y:.2f} million Sm³<extra></extra>",
            name="Field",
        )
    )
    fig.update_layout(
        height=380,
        margin=MARGIN,
        xaxis_title="Cumulative water injected (million Sm³)",
        yaxis_title="Cumulative oil (million Sm³)",
        xaxis_range=_padded(cumulative["cum_wi"], share=0.02),
        yaxis_range=_padded(cumulative["cum_oil"]),
        showlegend=False,
    )
    return _finish(fig)


def efficiency_by_year(efficiency: pd.Series) -> go.Figure:
    fig = go.Figure(
        go.Bar(
            x=[str(year) for year in efficiency.index],
            y=efficiency.values,
            marker=dict(color=style.OIL, cornerradius=4),
            hovertemplate="%{x}: %{y:.2f} Sm³ of oil per Sm³ injected<extra></extra>",
        )
    )
    fig.update_layout(
        height=380,
        margin=MARGIN,
        yaxis_title="Oil per unit of water injected (Sm³/Sm³)",
        yaxis_range=_to_top(efficiency.values),
        bargap=0.35,
        showlegend=False,
    )
    return _finish(fig)


def rate_against_cumulative(curve: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    for well, colour in style.WELLS.items():
        rows = curve[curve["well"] == well]
        if rows.empty:
            continue
        fig.add_trace(
            go.Scatter(
                x=rows["cum_oil"] / 1e6,
                y=rows["oil_rate"],
                mode="lines+markers",
                name=well,
                line=dict(color=colour, width=1.8),
                marker=dict(size=4),
                customdata=rows["month"].dt.strftime("%b %Y"),
                hovertemplate=(
                    f"{well}, %{{customdata}}<br>%{{y:,.0f}} Sm³/d<br>Cumulative %{{x:.2f}} million Sm³<extra></extra>"
                ),
            )
        )
    fig.update_layout(
        height=420,
        margin=MARGIN,
        xaxis_title="Well's cumulative oil (million Sm³)",
        yaxis_title="Oil rate while flowing (Sm³/d, log scale)",
        yaxis_type="log",
        yaxis=dict(tickvals=LOG_TICKS, ticktext=[f"{v:,}" for v in LOG_TICKS], range=_log_padded(curve["oil_rate"])),
        legend=LEGEND,
    )
    return _finish(fig)
