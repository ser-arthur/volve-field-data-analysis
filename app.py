import pandas as pd
import streamlit as st

from dashboard import figures, text, well_figures
from volve import data, events, field, pressure, states, wells

# ==========================================
# 1. CONFIGURATION & STYLING
# ==========================================
st.set_page_config(layout="wide", page_title=text.APP_TITLE, page_icon=text.PAGE_ICON)

st.markdown(
    """
    <style>
    /* Room above each section heading */
    [data-testid="stMain"] h3 { padding-top: 2.25rem; }

    /* Metric Cards (Dark Console) */
    div[data-testid="stMetric"] {
        background-color: #161B22;
        border: 1px solid #30363D;
        padding: 15px;
        border-radius: 8px;
        transition: transform 0.2s, border-color 0.2s;
    }
    div[data-testid="stMetric"]:hover {
        transform: translateY(-2px);
        border-color: #4B5563;
    }
    div[data-testid="stMetric"] [data-testid="stMetricLabel"] p {
        color: #8B949E !important;
    }
    div[data-testid="stMetric"] [data-testid="stMetricValue"] {
        color: #FAFAFA !important;
        font-family: "Space Grotesk", sans-serif;
        font-variant-numeric: tabular-nums;
        font-weight: 600;
        letter-spacing: -0.02em;
        font-size: clamp(1.5rem, 2.3vw, 2.25rem);
    }

    /* Card labels wrap instead of being cut off, and values line up along the bottom */
    [data-testid="stHorizontalBlock"]:has([data-testid="stMetric"]) [data-testid="stVerticalBlock"],
    [data-testid="stHorizontalBlock"]:has([data-testid="stMetric"]) [data-testid="stElementContainer"] {
        height: 100%;
    }
    div[data-testid="stMetric"],
    div[data-testid="stMetric"] > div {
        height: 100%;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
    }
    div[data-testid="stMetric"] [data-testid="stMetricLabel"] [data-testid="stMarkdownContainer"],
    div[data-testid="stMetric"] [data-testid="stMetricLabel"] p {
        white-space: normal;
        overflow: visible;
        text-overflow: clip;
        text-wrap: balance;
    }
    </style>
""",
    unsafe_allow_html=True,
)


@st.cache_data
def load_field():
    days = states.classify(data.load_daily())
    return {
        "days": days,
        "monthly": field.field_series(days, monthly=True),
        "daily": field.field_series(days, monthly=False),
        "stops": field.field_stops(days, min_days=5),
        "arrivals": field.water_arrival(days)["arrival"],
        "crossing": field.water_cut_crossing(field.field_monthly(days), 50),
        "regimes": field.gor_regimes(days),
        "cumulative": field.cumulative_volumes(days),
        "efficiency": field.injection_efficiency(days),
        "curve": field.well_rate_vs_cumulative(days),
    }


@st.cache_data
def load_wells():
    days = load_field()["days"]
    readings = pressure.shut_in_readings(days)
    return {
        "roles": wells.wells_by_role(days),
        "lives": wells.lives(days),
        "readings": readings,
        "periods": pressure.shut_in_periods(days, readings),
        "flowing": pressure.flowing(days),
        "failed_from": days[days["gauge"] == "failed"].groupby("well")["date"].min().to_dict(),
    }


@st.cache_data
def well_series(well, role, monthly):
    return wells.well_series(load_field()["days"], well, role, monthly)


@st.cache_data
def well_stops(well, role):
    return wells.stops(load_field()["days"], well, role)


def in_window(series, start, end, monthly):
    if monthly:
        month_end = series.index + pd.offsets.MonthEnd(0)
        return series[(month_end >= start) & (series.index <= end)]
    return series.loc[start:end]


def wells_label(names):
    return ", ".join(names) if names else "none"


def in_range(frame, start, end, column="date"):
    return frame[frame[column].between(start, end)]


def shows(*paragraphs):
    """The findings under a chart; empty paragraphs are skipped."""
    for paragraph in filter(None, paragraphs):
        st.markdown(paragraph)


# ==========================================
# 2. SIDEBAR NAVIGATION
# ==========================================
st.sidebar.title(text.APP_TITLE)
page = st.sidebar.radio(text.PAGE_LABEL, [text.FIELD_PAGE, text.WELL_PAGE])

st.sidebar.markdown("---")

on_stream = load_field()["days"]
on_stream = on_stream[on_stream["hours"] > 0]["date"]
min_date = on_stream.min().date()
max_date = on_stream.max().date()
start_date, end_date = st.sidebar.slider(
    text.RANGE_LABEL, value=(min_date, max_date), min_value=min_date, max_value=max_date, format="YYYY-MM-DD"
)

resolution = st.sidebar.radio(text.RESOLUTION_LABEL, [text.MONTHLY, text.DAILY], index=0)
is_monthly = resolution == text.MONTHLY

st.sidebar.markdown("---")
st.sidebar.caption(text.CREDIT)

# ==========================================
# PAGE 1: FIELD OVERVIEW
# ==========================================
if page == text.FIELD_PAGE:
    st.title(text.FIELD_TITLE)
    st.markdown(text.FIELD_INTRO)
    tables = load_field()
    days = tables["days"]
    start, end = pd.Timestamp(start_date), pd.Timestamp(end_date)
    h = field.headline(days, start, end)

    st.markdown(text.SUMMARY_HEADING)
    help_text = text.FIELD_CARD_HELP
    whole = (start_date, end_date) == (min_date, max_date)
    period = f"**{text.FIELD_LIFE if whole else text.CHOSEN_DATES}: {start:%d %b %Y} to {end:%d %b %Y}**"
    if h.period is not None:
        totals = field.totals(days, start, end)
        st.markdown(period)
        c1, c2, c3 = st.columns(3)
        c1.metric("Oil produced (million\u00a0Sm³)", f"{totals.oil:.2f}", help=help_text["oil"])
        c2.metric("Water injected (million\u00a0Sm³)", f"{totals.injected:.2f}", help=help_text["injected"])
        c3.metric("Voidage replacement ratio", f"{totals.vrr:.2f}", help=help_text["vrr"])
        period = f"**{text.LAST_FULL_MONTH}: {h.period:%B %Y}**"
    st.markdown(period)
    c1, c2, c3 = st.columns(3)
    c1.metric("Oil rate (Sm³/d)", f"{h.oil_rate:,.0f}", help=help_text["oil_rate"])
    c2.metric("Water cut (%)", f"{h.water_cut:.1f}", help=help_text["water_cut"])
    c3.metric("Voidage replacement ratio", f"{h.vrr:.2f}", help=help_text["vrr"])
    to_the_end = h.period is not None and end_date == max_date
    st.caption(text.summary_caption(wells_label(h.producers), wells_label(h.injectors), to_the_end))

    series = in_window(tables["monthly"] if is_monthly else tables["daily"], start, end, is_monthly)
    stops = tables["stops"]

    st.markdown("---")
    st.markdown("### 1. Production")
    st.caption(text.field_production_plotted(is_monthly))
    st.plotly_chart(
        figures.production(series, tables["arrivals"], tables["crossing"], stops, start, end, is_monthly),
        width="stretch",
    )
    shows(text.FIELD_PRODUCTION_SHOWS)

    st.markdown("### 2. Voidage Replacement")
    st.caption(text.voidage_plotted(is_monthly))
    st.plotly_chart(figures.voidage(series, stops, start, end, is_monthly), width="stretch")
    shows(text.VOIDAGE_SHOWS, text.VOIDAGE_LIMIT)

    st.markdown("### 3. Water Cut and Gas-Oil Ratio")
    st.caption(text.phase_plotted(is_monthly))
    st.plotly_chart(figures.phase(series, tables["regimes"], stops, start, end), width="stretch")
    shows(text.PHASE_SHOWS, text.PHASE_ALLOCATION, text.PHASE_MAY_2008)

    st.markdown("### 4. Injection Efficiency")
    st.caption(text.EFFICIENCY_PLOTTED)
    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(figures.cumulative_injection(tables["cumulative"].loc[start:end]), width="stretch")
    with c2:
        efficiency = tables["efficiency"]
        st.plotly_chart(
            figures.efficiency_by_year(efficiency[(efficiency.index >= start.year) & (efficiency.index <= end.year)]),
            width="stretch",
        )
    shows(text.EFFICIENCY_SHOWS)

    st.markdown("### 5. Oil Rate Against Cumulative Oil")
    st.caption(text.RATE_CUMULATIVE_PLOTTED)
    curve = tables["curve"]
    month_start = curve["month"].dt.start_time
    st.plotly_chart(
        figures.rate_against_cumulative(curve[(month_start >= start.to_period("M").start_time) & (month_start <= end)]),
        width="stretch",
    )
    shows(text.RATE_CUMULATIVE_SHOWS)

# ==========================================
# PAGE 2: WELL DIAGNOSTICS
# ==========================================
elif page == text.WELL_PAGE:
    st.title(text.WELL_TITLE)
    st.markdown(text.WELL_INTRO)
    tables = load_field()
    days = tables["days"]
    well_tables = load_wells()
    start, end = pd.Timestamp(start_date), pd.Timestamp(end_date)
    unit = "Sm³/d, monthly average" if is_monthly else "Sm³/d"

    c_sel1, c_sel2 = st.columns([1, 3])
    with c_sel1:
        well_type = st.radio("Well type:", ["Producers", "Injectors"])
    role = wells.PRODUCER if well_type == "Producers" else wells.INJECTOR
    with c_sel2:
        well_list = well_tables["roles"][role]
        default_ix = well_list.index("F-14") if "F-14" in well_list else 0
        selected_well = st.selectbox("Well:", well_list, index=default_ix)

    life = well_tables["lives"].set_index(["well", "role"]).loc[(selected_well, role)]
    summary = wells.summary(days, selected_well, role, start, end)
    lo = max(start, life["start"])
    hi = min(end, life["end"])

    def well_heading():
        st.markdown(f"### {selected_well}")
        if summary is None:
            st.info(text.well_outside_range(selected_well, role, life["start"], life["end"]))
            return False
        volume = "Oil produced" if role == wells.PRODUCER else "Water injected"
        rate = "Oil rate while flowing" if role == wells.PRODUCER else "Injection rate while injecting"
        help_text = text.WELL_CARD_HELP
        c1, c2, c3 = st.columns(3)
        c1.metric(f"{volume} (million\u00a0Sm³)", f"{summary['volume']:.2f}", help=help_text[volume])
        c2.metric("Uptime (% of hours)", f"{summary['uptime']:.1f}", help=help_text["Uptime"])
        c3.metric(f"{rate} (Sm³/d)", f"{summary['rate']:,.0f}", help=help_text[rate])
        st.caption(text.well_caption(selected_well, role, summary["start"], summary["end"]))
        return True

    if role == wells.PRODUCER:
        tab1, tab2, tab3 = st.tabs(["Individual Well", "Comparison", "Reservoir Pressure"])

        with tab1:
            if well_heading():
                series = in_window(well_series(selected_well, role, is_monthly), lo, hi, is_monthly)
                stops = well_stops(selected_well, role)
                arrival = tables["arrivals"]
                arrivals = {selected_well: arrival[selected_well]} if selected_well in arrival else {}
                marked = events.for_well(selected_well, lo, hi)

                st.markdown("### 1. Production")
                has_arrival = bool(arrivals) and lo <= arrivals[selected_well].start_time <= hi
                st.caption(text.well_production_plotted(selected_well, is_monthly, has_arrival, bool(marked)))
                st.plotly_chart(
                    figures.production(
                        series, arrivals, None, stops, lo, hi, is_monthly, figures.WELL_STOP_LABEL, marked
                    ),
                    width="stretch",
                )
                for event in marked:
                    st.markdown(f"**{event.when}.** {event.note}")

                st.markdown("### 2. Water Cut and Gas-Oil Ratio")
                st.caption(text.well_phase_plotted(selected_well))
                st.plotly_chart(
                    figures.phase(series, tables["regimes"], stops, lo, hi, figures.WELL_STOP_LABEL),
                    width="stretch",
                )

                st.markdown("### 3. Water Cut Against Cumulative Oil")
                st.caption(text.well_cut_cumulative_plotted(bool(marked)))
                st.plotly_chart(
                    well_figures.water_cut_against_cumulative(series, selected_well, marked),
                    width="stretch",
                )

                st.markdown("### 4. Downhole Pressure")
                flowing = in_range(well_tables["flowing"], lo, hi)
                flowing = flowing[flowing["well"] == selected_well]
                shut_in = in_range(well_tables["readings"], lo, hi)
                shut_in = shut_in[shut_in["well"] == selected_well]
                if flowing.empty and shut_in.empty:
                    st.info(text.no_gauge(selected_well))
                else:
                    st.caption(text.WELL_PRESSURE_PLOTTED)
                    hours = well_series(selected_well, role, False).loc[lo:hi, "hours"]
                    st.plotly_chart(
                        well_figures.well_pressure(
                            flowing,
                            shut_in,
                            hours,
                            well_tables["failed_from"].get(selected_well),
                            selected_well,
                            lo,
                            hi,
                        ),
                        width="stretch",
                    )
                    periods = well_tables["periods"]
                    mine = periods[(periods["well"] == selected_well) & periods["start"].between(lo, hi)]
                    speed = pressure.build_up_speed(mine, well_tables["readings"])
                    build_up = None
                    if not speed.empty:
                        row = speed.iloc[0]
                        build_up = text.build_up_sentence(
                            selected_well, int(row["periods"]), row["day_2_change"], row["day_3_change"]
                        )
                    failed_from = well_tables["failed_from"].get(selected_well)
                    failed = text.gauge_failed(failed_from) if failed_from is not None and failed_from <= hi else None
                    shows(build_up, failed)

        with tab2:
            producers = well_tables["roles"][wells.PRODUCER]
            all_series = {
                w: in_window(well_series(w, wells.PRODUCER, is_monthly), start, end, is_monthly) for w in producers
            }
            all_series = {w: s for w, s in all_series.items() if len(s)}

            c1, c2 = st.columns(2)
            with c1:
                st.markdown("### 1. Oil Rate by Well")
                st.caption(text.comparison_rate_plotted(is_monthly))
                st.plotly_chart(
                    well_figures.lines_by_well(
                        {w: s["oil"] for w, s in all_series.items()}, f"Oil rate ({unit})", "%{y:,.0f} Sm³/d"
                    ),
                    width="stretch",
                )
            with c2:
                st.markdown("### 2. Water Cut by Well")
                st.caption(text.comparison_cut_plotted(is_monthly))
                field_series = in_window(tables["monthly"] if is_monthly else tables["daily"], start, end, is_monthly)
                st.plotly_chart(
                    well_figures.lines_by_well(
                        {w: s["water_cut"] for w, s in all_series.items()},
                        "Water cut (%)",
                        "%{y:.1f}%",
                        reference=field_series["water_cut"],
                    ),
                    width="stretch",
                )
            shows(text.COMPARISON_SHOWS)

            st.markdown("### 3. Well Rankings")
            st.caption(text.RANKINGS_PLOTTED)
            uptime = wells.uptime(days, wells.PRODUCER, start, end)
            c1, c2 = st.columns(2)
            with c1:
                st.plotly_chart(
                    well_figures.bars_by_well(uptime, "oil", "Oil produced in the range (million Sm³)", ".2f"),
                    width="stretch",
                )
            with c2:
                st.plotly_chart(
                    well_figures.bars_by_well(
                        uptime, "uptime", "Uptime over each well's own life (% of hours)", ".1f", top=100
                    ),
                    width="stretch",
                )

            st.markdown("### 4. Oil Rate While Flowing, by Year")
            st.caption(text.RATE_BY_YEAR_PLOTTED)
            st.plotly_chart(
                well_figures.rate_while_flowing(wells.rate_while_flowing(days, start, end)),
                width="stretch",
            )
            shows(text.RATE_BY_YEAR_SHOWS)

            st.markdown("### 5. Activity by Well")
            st.caption(text.ACTIVITY_PLOTTED)
            st.plotly_chart(
                well_figures.activity(wells.activity(days, start, end), wells.activity_rows(days)), width="stretch"
            )

        with tab3:
            readings = in_range(well_tables["readings"], start, end)
            st.markdown(text.RESERVOIR_INTRO)

            st.markdown("### 1. Shut-In Pressure by Well")
            if readings.empty:
                st.info(text.NO_SHUT_IN)
            else:
                st.caption(text.SHUT_IN_PLOTTED)
                st.plotly_chart(well_figures.shut_in_by_well(readings), width="stretch")
                shows(text.SHUT_IN_SHOWS)

            st.markdown("### 2. Build-Up After Shutting In")
            in_range_periods = well_tables["periods"][well_tables["periods"]["start"].between(start, end)]
            speed = pressure.build_up_speed(in_range_periods, well_tables["readings"])
            if speed.empty:
                st.info(text.NO_BUILD_UP)
            else:
                st.caption(text.BUILD_UP_PLOTTED)
            periods = well_tables["periods"]
            periods = periods[(periods["readings"] >= 5) & periods["start"].between(start, end)]
            labels = {
                f"{p.well}, from {p.start:%d %b %Y} ({p.days} days)": i
                for i, p in zip(periods.index, periods.itertuples())
            }
            longest = periods.nlargest(2, "days").index
            chosen = []
            if labels:
                chosen = st.multiselect(
                    text.BUILD_UP_CHOICE, list(labels), default=[key for key, i in labels.items() if i in longest]
                )
            if chosen:
                curves = {}
                for key in chosen:
                    period = periods.loc[labels[key]]
                    curves[key] = (period["well"], pressure.build_up(well_tables["readings"], period))
                st.plotly_chart(well_figures.build_ups(curves), width="stretch")
            if not speed.empty:
                st.dataframe(
                    speed.rename(
                        columns={
                            "well": "Well",
                            "periods": "Periods (3+ readings)",
                            "day_2_change": "Median change, day 1 to 2 (bar)",
                            "day_3_change": "Median change, day 2 to 3 (bar)",
                            "longest_days": "Longest period (days)",
                        }
                    ),
                    hide_index=True,
                    column_config={
                        "Median change, day 1 to 2 (bar)": st.column_config.NumberColumn(format="%.2f"),
                        "Median change, day 2 to 3 (bar)": st.column_config.NumberColumn(format="%.2f"),
                    },
                )
                shows(text.BUILD_UP_SHOWS)

            st.markdown("### 3. Same-Day Shut-In Readings")
            pairs = pressure.same_day(readings)
            if pairs.empty:
                st.info(text.NO_SAME_DAY)
            else:
                st.caption(text.SAME_DAY_PLOTTED)
                st.plotly_chart(well_figures.same_day(readings), width="stretch")
                table = (
                    pairs.assign(pair=pairs["well_a"] + " and " + pairs["well_b"])
                    .groupby("pair")
                    .agg(
                        days=("date", "size"),
                        median=("difference", "median"),
                        largest=("difference", lambda d: d.abs().max()),
                        first=("date", "min"),
                        last=("date", "max"),
                    )
                    .reset_index()
                )
                st.dataframe(
                    table.rename(
                        columns={
                            "pair": "Wells (first minus second)",
                            "days": "Shared days",
                            "median": "Median difference (bar)",
                            "largest": "Largest difference (bar)",
                            "first": "First",
                            "last": "Last",
                        }
                    ),
                    hide_index=True,
                    column_config={
                        "Median difference (bar)": st.column_config.NumberColumn(format="%.1f"),
                        "Largest difference (bar)": st.column_config.NumberColumn(format="%.1f"),
                        "First": st.column_config.DateColumn(format="D MMM YYYY"),
                        "Last": st.column_config.DateColumn(format="D MMM YYYY"),
                    },
                )
                shows(text.SAME_DAY_SHOWS)

    else:
        if well_heading():
            series = in_window(well_series(selected_well, role, is_monthly), lo, hi, is_monthly)
            st.markdown("### 1. Injection")
            st.caption(text.injection_plotted(is_monthly))
            st.plotly_chart(
                well_figures.injection(series, well_stops(selected_well, role), lo, hi, is_monthly),
                width="stretch",
            )
