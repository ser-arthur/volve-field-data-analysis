import pandas as pd
import streamlit as st

from dashboard import figures, well_figures
from volve import data, events, field, pressure, states, wells

# ==========================================
# 1. CONFIGURATION & STYLING
# ==========================================
st.set_page_config(layout="wide", page_title="Volve Field Analytics", page_icon="🛢️")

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
        font-family: "Martian Mono", monospace;
        font-variant-numeric: tabular-nums;
        font-weight: 500;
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


def period_label(h):
    if h.period is not None:
        return h.period.strftime("%B %Y")
    if h.start.month == h.end.month and h.start.year == h.end.year:
        return f"{h.start.day}–{h.end.day} {h.end.strftime('%B %Y')}"
    return f"{h.start.strftime('%d %b %Y')} to {h.end.strftime('%d %b %Y')}"


def wells_label(names):
    return ", ".join(names) if names else "none"


def in_range(frame, start, end, column="date"):
    return frame[frame[column].between(start, end)]


# ==========================================
# 2. SIDEBAR NAVIGATION
# ==========================================
st.sidebar.title("🛢️ Volve Analytics")
page = st.sidebar.radio("Navigation:", ["1. Field Overview", "2. Well Diagnostics"])

st.sidebar.markdown("---")
st.sidebar.header("⚙️ Settings")

on_stream = load_field()["days"]
on_stream = on_stream[on_stream["hours"] > 0]["date"]
min_date = on_stream.min().date()
max_date = on_stream.max().date()
start_date, end_date = st.sidebar.slider(
    "Analysis Period:", value=(min_date, max_date), min_value=min_date, max_value=max_date, format="YYYY-MM-DD"
)

resample_freq = st.sidebar.radio("Data Resolution:", ["Monthly (Smoothed)", "Daily (Granular)"], index=0)
is_monthly = "Monthly" in resample_freq

# ==========================================
# PAGE 1: FIELD OVERVIEW
# ==========================================
if page == "1. Field Overview":
    st.title("Field Analytics Dashboard")
    tables = load_field()
    days = tables["days"]
    start, end = pd.Timestamp(start_date), pd.Timestamp(end_date)
    h = field.headline(days, start, end)

    st.markdown("### Field-Wide Production Metrics")
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Oil rate (Sm³/d)", f"{h.oil_rate:,.0f}")
    c2.metric("Water cut (%)", f"{h.water_cut:.1f}")
    c3.metric("VRR, surface volumes", f"{h.vrr:.2f}")
    c4.metric("Cumulative VRR", f"{h.cum_vrr:.2f}")
    c5.metric("Cumulative oil (million Sm³)", f"{h.cum_oil:.2f}")
    st.caption(
        f"{period_label(h)}. Producers: {wells_label(h.producers)}. Injectors: {wells_label(h.injectors)}."
        f" Cumulative figures run from the start of the record to {h.end:%d %B %Y}."
    )

    series = in_window(tables["monthly"] if is_monthly else tables["daily"], start, end, is_monthly)
    stops = tables["stops"]

    st.markdown("---")
    st.markdown("### 1. Production")
    st.plotly_chart(
        figures.production(series, tables["arrivals"], tables["crossing"], stops, start, end, is_monthly),
        width="stretch",
    )

    st.markdown("### 2. Voidage Replacement")
    st.plotly_chart(figures.voidage(series, stops, start, end, is_monthly), width="stretch")

    st.markdown("### 3. Water Cut and Gas-Oil Ratio")
    st.plotly_chart(figures.phase(series, tables["regimes"], stops, start, end), width="stretch")

    st.markdown("### 4. Injection Efficiency")
    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(figures.cumulative_injection(tables["cumulative"].loc[start:end]), width="stretch")
    with c2:
        efficiency = tables["efficiency"]
        st.plotly_chart(
            figures.efficiency_by_year(efficiency[(efficiency.index >= start.year) & (efficiency.index <= end.year)]),
            width="stretch",
        )

    st.markdown("### 5. Oil Rate Against Cumulative Oil")
    curve = tables["curve"]
    month_start = curve["month"].dt.start_time
    st.plotly_chart(
        figures.rate_against_cumulative(curve[(month_start >= start.to_period("M").start_time) & (month_start <= end)]),
        width="stretch",
    )

# ==========================================
# PAGE 2: WELL DIAGNOSTICS
# ==========================================
elif page == "2. Well Diagnostics":
    st.title("Well Performance Diagnostics")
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
            st.info(
                f"{selected_well} has no days as {'a producer' if role == wells.PRODUCER else 'an injector'}"
                f" in the selected range. Its life in that role runs from {life['start']:%d %b %Y}"
                f" to {life['end']:%d %b %Y}."
            )
            return False
        volume = "Oil produced" if role == wells.PRODUCER else "Water injected"
        rate = "Oil rate while flowing" if role == wells.PRODUCER else "Injection rate while injecting"
        c1, c2, c3 = st.columns(3)
        c1.metric(f"{volume} (million Sm³)", f"{summary['volume']:.2f}")
        c2.metric("Uptime (% of hours)", f"{summary['uptime']:.1f}")
        c3.metric(f"{rate} (Sm³/d)", f"{summary['rate']:,.0f}")
        st.caption(
            f"{summary['start']:%d %b %Y} to {summary['end']:%d %b %Y}: the part of {selected_well}'s life as"
            f" {'a producer' if role == wells.PRODUCER else 'an injector'} inside the selected range."
        )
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
                st.plotly_chart(
                    figures.production(
                        series, arrivals, None, stops, lo, hi, is_monthly, figures.WELL_STOP_LABEL, marked
                    ),
                    width="stretch",
                )

                st.markdown("### 2. Water Cut and Gas-Oil Ratio")
                st.plotly_chart(
                    figures.phase(series, tables["regimes"], stops, lo, hi, figures.WELL_STOP_LABEL),
                    width="stretch",
                )

                st.markdown("### 3. Water Cut Against Cumulative Oil")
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
                    st.info(f"{selected_well} has no downhole gauge readings in this range.")
                else:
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

        with tab2:
            producers = well_tables["roles"][wells.PRODUCER]
            all_series = {
                w: in_window(well_series(w, wells.PRODUCER, is_monthly), start, end, is_monthly) for w in producers
            }
            all_series = {w: s for w, s in all_series.items() if len(s)}

            c1, c2 = st.columns(2)
            with c1:
                st.markdown("### 1. Oil Rate by Well")
                st.plotly_chart(
                    well_figures.lines_by_well(
                        {w: s["oil"] for w, s in all_series.items()}, f"Oil rate ({unit})", "%{y:,.0f} Sm³/d"
                    ),
                    width="stretch",
                )
            with c2:
                st.markdown("### 2. Water Cut by Well")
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

            st.markdown("### 3. Well Rankings")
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
            st.plotly_chart(
                well_figures.rate_while_flowing(wells.rate_while_flowing(days, start, end)),
                width="stretch",
            )

            st.markdown("### 5. Activity by Well")
            order = list(dict.fromkeys(producers + well_tables["roles"][wells.INJECTOR]))
            st.plotly_chart(well_figures.activity(wells.activity(days, start, end), order), width="stretch")

        with tab3:
            readings = in_range(well_tables["readings"], start, end)

            st.markdown("### 1. Shut-In Pressure by Well")
            if readings.empty:
                st.info("No shut-in readings in the selected range.")
            else:
                st.plotly_chart(well_figures.shut_in_by_well(readings), width="stretch")

            st.markdown("### 2. Build-Up After Shutting In")
            periods = well_tables["periods"]
            periods = periods[(periods["readings"] >= 5) & periods["start"].between(start, end)]
            labels = {
                f"{p.well}, from {p.start:%d %b %Y} ({p.days} days)": i
                for i, p in zip(periods.index, periods.itertuples())
            }
            preferred = [
                key for key in labels if key.startswith(("F-14, from 14 Aug 2012", "F-15 D, from 26 Nov 2014"))
            ]
            chosen = st.multiselect(
                "Shut-in periods with five or more readings:", list(labels), default=preferred or list(labels)[:2]
            )
            if chosen:
                curves = {}
                for key in chosen:
                    period = periods.loc[labels[key]]
                    curves[key] = (period["well"], pressure.build_up(well_tables["readings"], period))
                st.plotly_chart(well_figures.build_ups(curves), width="stretch")
            in_range_periods = well_tables["periods"][well_tables["periods"]["start"].between(start, end)]
            speed = pressure.build_up_speed(in_range_periods, well_tables["readings"])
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

            st.markdown("### 3. Same-Day Shut-In Readings")
            pairs = pressure.same_day(readings)
            if pairs.empty:
                st.info("No two producers were shut in on the same day in the selected range.")
            else:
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

    else:
        if well_heading():
            series = in_window(well_series(selected_well, role, is_monthly), lo, hi, is_monthly)
            st.markdown("### 1. Injection")
            st.plotly_chart(
                well_figures.injection(series, well_stops(selected_well, role), lo, hi, is_monthly),
                width="stretch",
            )
