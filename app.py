from __future__ import annotations

from datetime import date, datetime

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import polars as pl
import streamlit as st

from src import service
from src.transform import find_peak, pivot_heatmap
from src.utils import (
    MAX_DATE,
    MIN_DATE,
    PAYMENT_LABELS,
    RATECODE_LABELS,
    Filters,
    fmt_int,
    fmt_money,
    format_peak,
)

TAXI_YELLOW = "#F5C518"
TAXI_GOLD = "#D4A017"
TAXI_ASPHALT = "#111827"
TAXI_SLATE = "#374151"
TAXI_MUTED = "#6B7280"
TAXI_RED = "#B91C1C"
TAXI_SCALE = [
    [0.0, "#FFF8D6"],
    [0.35, "#FDE047"],
    [0.7, "#F5C518"],
    [1.0, "#92400E"],
]
ANOMALY_SCALE = [
    [0.0, "#FFF7ED"],
    [0.5, "#F59E0B"],
    [1.0, "#B91C1C"],
]

st.set_page_config(
    page_title="NYC Mobility Analytics Dashboard",
    page_icon=":material/local_taxi:",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    :root {
        --taxi-yellow: #F5C518;
        --taxi-gold: #D4A017;
        --taxi-asphalt: #111827;
        --taxi-slate: #374151;
        --taxi-cream: #FAF7EF;
        --taxi-surface: #FFFDF7;
        --taxi-border: #E7DFC6;
        --taxi-muted: #6B7280;
    }
    .stApp {
        background:
            radial-gradient(circle at 92% 0%, rgba(245, 197, 24, .18), transparent 28rem),
            var(--taxi-cream);
        color: var(--taxi-asphalt);
    }
    .block-container { max-width: 1540px; padding-top: 1.4rem; padding-bottom: 2.5rem; }
    header[data-testid="stHeader"] { background: rgba(250, 247, 239, .88); }
    .stApp h1 { color: var(--taxi-asphalt); font-weight: 800; letter-spacing: -.035em; }
    .stApp h3, .stApp h4 { color: var(--taxi-asphalt); letter-spacing: -.015em; }
    .stApp h3 { border-left: 4px solid var(--taxi-yellow); padding-left: .65rem; font-weight: 750; }
    .stApp h4 { color: var(--taxi-slate); font-weight: 700; }
    .taxi-badge {
        display: inline-flex; align-items: center; gap: .35rem;
        background: var(--taxi-yellow); color: var(--taxi-asphalt);
        border-radius: 999px; padding: .3rem .75rem;
        font-size: .7rem; font-weight: 800; letter-spacing: .11em; text-transform: uppercase;
    }
    .taxi-subtitle { color: var(--taxi-slate); font-size: 1.04rem; max-width: 760px; margin-top: -.35rem; }
    .taxi-meta { display: flex; flex-wrap: wrap; gap: .55rem; margin: .35rem 0 1.25rem; }
    .taxi-meta span {
        background: var(--taxi-surface); border: 1px solid var(--taxi-border);
        border-left: 4px solid var(--taxi-yellow); border-radius: 10px;
        padding: .42rem .72rem; color: var(--taxi-slate); font-size: .86rem;
        box-shadow: 0 4px 12px rgba(17, 24, 39, .04);
    }
    .taxi-meta strong { color: var(--taxi-asphalt); }
    section[data-testid="stSidebar"] { background: var(--taxi-asphalt); border-right: 1px solid #2B3442; }
    section[data-testid="stSidebar"] h1 {
        color: var(--taxi-yellow); font-size: 1.25rem; font-weight: 800;
        letter-spacing: .05em; text-transform: uppercase;
    }
    section[data-testid="stSidebar"] p,
    section[data-testid="stSidebar"] label,
    section[data-testid="stSidebar"] .stMarkdown { color: #F8FAFC; }
    section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] { color: #CBD5E1; }
    section[data-testid="stSidebar"] [data-testid="stAlert"] p { color: inherit; }
    section[data-testid="stSidebar"] button[kind="secondary"] {
        background: var(--taxi-yellow) !important; border: 1px solid var(--taxi-yellow) !important;
        color: var(--taxi-asphalt) !important; border-radius: 10px; font-weight: 750;
    }
    section[data-testid="stSidebar"] button[kind="secondary"]:hover {
        background: #FFD84D !important; border-color: #FFD84D !important;
    }
    section[data-testid="stSidebar"] [data-baseweb="select"] > div,
    section[data-testid="stSidebar"] [data-baseweb="input"] > div { border-color: #4B5563 !important; }
    section[data-testid="stSidebar"] [data-baseweb="select"] > div:focus-within,
    section[data-testid="stSidebar"] [data-baseweb="input"] > div:focus-within {
        border-color: var(--taxi-yellow) !important;
        box-shadow: 0 0 0 1px var(--taxi-yellow);
    }
    div[data-testid="stMetric"] {
        background: linear-gradient(180deg, var(--taxi-surface), #FFF8E1);
        border: 1px solid var(--taxi-border); border-top: 4px solid var(--taxi-yellow);
        border-radius: 14px; padding: 16px 18px; box-shadow: 0 6px 18px rgba(17, 24, 39, .05);
    }
    div[data-testid="stMetricLabel"] {
        color: var(--taxi-muted); font-weight: 700; text-transform: uppercase;
        letter-spacing: .06em; font-size: .72rem;
    }
    div[data-testid="stMetricValue"] { color: var(--taxi-asphalt); font-size: 1.5rem; font-weight: 800; }
    div[data-testid="stButtonGroup"] button[kind="segmented_control"] {
        background: var(--taxi-surface) !important; color: var(--taxi-slate) !important;
        border-color: var(--taxi-border) !important; font-weight: 650;
    }
    div[data-testid="stButtonGroup"] button[kind="segmented_controlActive"] {
        background: var(--taxi-yellow) !important; color: var(--taxi-asphalt) !important;
        border-color: var(--taxi-gold) !important; font-weight: 800 !important;
    }
    div[data-testid="stExpander"] {
        background: var(--taxi-surface); border: 1px solid var(--taxi-border); border-radius: 12px;
    }
    div[data-testid="stDataFrame"] {
        border: 1px solid var(--taxi-border); border-radius: 12px; overflow: hidden;
    }
    .stDownloadButton button {
        background: var(--taxi-asphalt) !important; color: var(--taxi-yellow) !important;
        border: 1px solid var(--taxi-asphalt) !important; border-radius: 999px !important; font-weight: 700;
    }
    .stDownloadButton button:hover {
        background: var(--taxi-slate) !important; border-color: var(--taxi-slate) !important;
        color: #FFD84D !important;
    }
    hr { border-color: var(--taxi-border) !important; }
    .taxi-footer {
        text-align: center; color: var(--taxi-muted); font-size: .82rem;
        letter-spacing: .02em; padding-top: .25rem;
    }

    /* --- Refined dashboard interface --- */
    .block-container {
        max-width: 1500px;
        padding-top: 1.1rem;
        padding-bottom: 3rem;
    }
    .taxi-hero {
        position: relative;
        overflow: hidden;
        padding: 2rem 2.15rem 1.65rem;
        margin: .2rem 0 1.35rem;
        color: #F9FAFB;
        border-radius: 22px;
        background:
            radial-gradient(circle at 88% 18%, rgba(245,197,24,.22), transparent 17rem),
            linear-gradient(125deg, #111827 0%, #1F2937 62%, #303B4B 100%);
        box-shadow: 0 16px 38px rgba(17,24,39,.13);
        border: 1px solid rgba(255,255,255,.08);
    }
    .taxi-hero:after {
        content: "NYC";
        position: absolute;
        right: 2rem;
        bottom: -2.6rem;
        color: rgba(255,255,255,.035);
        font-size: clamp(6rem, 16vw, 13rem);
        line-height: 1;
        font-weight: 900;
        letter-spacing: -.08em;
        pointer-events: none;
    }
    .taxi-hero-top, .taxi-hero-foot {
        display: flex;
        align-items: center;
        flex-wrap: wrap;
        gap: .7rem;
    }
    .taxi-hero .taxi-badge {
        background: #F5C518;
        color: #111827;
        font-size: .67rem;
        letter-spacing: .1em;
    }
    .taxi-live {
        color: #D1D5DB;
        font-size: .68rem;
        font-weight: 800;
        letter-spacing: .1em;
    }
    .taxi-live span {
        display: inline-block;
        width: 7px;
        height: 7px;
        margin-right: .35rem;
        border-radius: 50%;
        background: #86EFAC;
        box-shadow: 0 0 0 4px rgba(134,239,172,.12);
    }
    .taxi-hero h1 {
        position: relative;
        z-index: 1;
        margin: 1.05rem 0 .55rem;
        color: #FFFFFF !important;
        font-size: clamp(2.1rem, 4.3vw, 3.55rem);
        line-height: 1.04;
        letter-spacing: -.055em;
        font-weight: 850;
    }
    .taxi-hero h1 span { color: #F5C518; }
    .taxi-hero p {
        position: relative;
        z-index: 1;
        max-width: 680px;
        margin: 0;
        color: #D1D5DB;
        font-size: 1rem;
        line-height: 1.65;
    }
    .taxi-hero-foot {
        position: relative;
        z-index: 1;
        margin-top: 1.4rem;
        padding-top: 1rem;
        border-top: 1px solid rgba(255,255,255,.13);
    }
    .taxi-hero-foot span {
        color: #E5E7EB;
        font-size: .76rem;
        font-weight: 650;
        padding: .38rem .68rem;
        border: 1px solid rgba(255,255,255,.13);
        border-radius: 999px;
        background: rgba(255,255,255,.055);
    }
    .stApp {
        background: #F4F6FA;
        color: #172033;
    }
    header[data-testid="stHeader"] { background: rgba(244,246,250,.92); }
    .stApp h2, .stApp h3, .stApp h4 { color: #172033; }
    .stApp h3 {
        margin-top: 1.35rem;
        padding: .25rem 0 .25rem .75rem;
        border-left: 4px solid #F5C518;
        font-size: 1.22rem;
        font-weight: 800;
    }
    .stApp [data-testid="stCaptionContainer"] p {
        color: #64748B;
        line-height: 1.55;
    }
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #111827 0%, #1F2937 100%);
        border-right: 1px solid #293548;
    }
    section[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {
        gap: .8rem;
    }
    section[data-testid="stSidebar"] h1 {
        color: #F5C518;
        font-size: 1.12rem;
        letter-spacing: .035em;
    }
    section[data-testid="stSidebar"] label {
        color: #E5E7EB !important;
        font-weight: 650;
    }
    section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
        color: #AEBACA !important;
    }
    section[data-testid="stSidebar"] [data-baseweb="select"] > div,
    section[data-testid="stSidebar"] [data-baseweb="input"] > div {
        background: #273449 !important;
        border: 1px solid #43516A !important;
        border-radius: 10px !important;
    }
    section[data-testid="stSidebar"] [data-baseweb="select"] *,
    section[data-testid="stSidebar"] input {
        color: #F8FAFC !important;
    }
    section[data-testid="stSidebar"] button[kind="secondary"] {
        width: 100%;
        min-height: 2.55rem;
        border-radius: 10px;
        background: #F5C518 !important;
        color: #111827 !important;
        font-weight: 800;
    }
    div[data-testid="stMetric"] {
        min-height: 116px;
        padding: 1rem 1.05rem;
        background: #FFFFFF;
        border: 1px solid #E5EAF1;
        border-top: 3px solid #F5C518;
        border-radius: 15px;
        box-shadow: 0 5px 18px rgba(15,23,42,.045);
    }
    div[data-testid="stMetricLabel"] p {
        color: #64748B !important;
        font-size: .72rem;
        font-weight: 800;
        letter-spacing: .055em;
        text-transform: uppercase;
    }
    div[data-testid="stMetricValue"] {
        color: #172033;
        font-size: clamp(1.1rem, 1.7vw, 1.55rem);
        font-weight: 850;
        letter-spacing: -.035em;
    }
    div[data-testid="stButtonGroup"] {
        padding: .35rem;
        border: 1px solid #E2E8F0;
        border-radius: 13px;
        background: #FFFFFF;
        box-shadow: 0 4px 14px rgba(15,23,42,.035);
    }
    div[data-testid="stButtonGroup"] button[kind="segmented_control"] {
        border-radius: 9px !important;
        min-height: 2.55rem;
    }
    div[data-testid="stButtonGroup"] button[kind="segmented_controlActive"] {
        background: #F5C518 !important;
        color: #111827 !important;
        border-radius: 9px !important;
    }
    div[data-testid="stPlotlyChart"],
    div[data-testid="stDataFrame"],
    div[data-testid="stExpander"] {
        border-radius: 14px;
    }
    div[data-testid="stPlotlyChart"] {
        padding: .25rem;
        background: #FFFFFF;
        border: 1px solid #E8EDF3;
        box-shadow: 0 4px 16px rgba(15,23,42,.035);
    }
    div[data-testid="stDataFrame"] {
        border: 1px solid #E2E8F0;
        background: #FFFFFF;
    }
    div[data-testid="stExpander"] {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
    }
    .taxi-meta {
        gap: .55rem;
        margin: .75rem 0 1.4rem;
    }
    .taxi-meta span {
        background: #FFFFFF;
        border: 1px solid #E5EAF1;
        border-left: 3px solid #F5C518;
        border-radius: 9px;
        box-shadow: none;
        font-size: .8rem;
    }
    .stDownloadButton button {
        min-height: 2.5rem;
        padding: 0 1rem;
        border-radius: 10px !important;
        background: #172033 !important;
        color: #F5C518 !important;
        font-weight: 750;
    }
    .taxi-footer {
        padding: 1.2rem 0 .2rem;
        color: #64748B;
        font-size: .78rem;
    }
    @media (max-width: 768px) {
        .taxi-hero { padding: 1.35rem 1.2rem; border-radius: 16px; }
        .taxi-hero-foot { gap: .45rem; }
        .taxi-hero-foot span { font-size: .68rem; }
    }

    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    '''
    <section class="taxi-hero">
        <div class="taxi-hero-top">
            <span class="taxi-badge">NYC YELLOW TAXI · 2025 TLC TRIP RECORDS</span>
            <span class="taxi-live"><span></span> ANALYTICS OVERVIEW</span>
        </div>
        <h1>NYC Mobility<br><span>Analytics Dashboard</span></h1>
        <p>Explore travel demand, fares, and taxi-zone mobility across New York City.</p>
        <div class="taxi-hero-foot">
            <span>48M+ source records</span>
            <span>Interactive data exploration</span>
            <span>DuckDB · Polars · Plotly</span>
        </div>
    </section>
    ''',
    unsafe_allow_html=True,
)


@st.cache_resource(show_spinner="Connecting to the 2025 taxi dataset...")
def initialize_dashboard() -> tuple[dict, dict]:
    service.warmup()
    return service.dataset_overview(), service.filter_options()


def _as_date(value: date | datetime | None, fallback: date) -> date:
    if value is None:
        return fallback
    return value.date() if isinstance(value, datetime) else value


def _to_pandas(frame: pl.DataFrame) -> pd.DataFrame:
    return frame.to_pandas()


def _money(value: object) -> str:
    if value is None or pd.isna(value):
        return "—"
    return fmt_money(float(value))


def _number(value: object, suffix: str = "") -> str:
    if value is None or pd.isna(value):
        return "—"
    return f"{float(value):,.2f}{suffix}"


def _show_empty() -> None:
    st.info("No trips match the current filters. Adjust the sidebar filters to continue.")


def _style_figure(fig, height: int | None = None):
    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Inter, Segoe UI, sans-serif", "color": TAXI_ASPHALT},
        title_font={"size": 16, "color": TAXI_ASPHALT},
        title_x=0.01,
        title_xanchor="left",
        margin={"l": 12, "r": 12, "t": 58, "b": 12},
        hoverlabel={"bgcolor": TAXI_ASPHALT, "font": {"color": "#F8FAFC"}},
        xaxis={"gridcolor": "#ECE4D0", "linecolor": "#D9CFB6", "zerolinecolor": "#E7DFC6"},
        yaxis={"gridcolor": "#ECE4D0", "linecolor": "#D9CFB6", "zerolinecolor": "#E7DFC6"},
        legend={"font": {"color": TAXI_SLATE}, "bgcolor": "rgba(0,0,0,0)"},
    )
    if height is not None:
        fig.update_layout(height=height)
    return fig


try:
    overview, options = initialize_dashboard()
except Exception as exc:
    st.error(f"Could not initialize the taxi dataset: {exc}")
    st.stop()

data_min = _as_date(overview["min_pickup"], MIN_DATE)
data_max = _as_date(overview["max_pickup"], MAX_DATE)
if data_max < data_min:
    data_min, data_max = MIN_DATE, MAX_DATE

st.markdown(
    f'<div class="taxi-meta">'
    f'<span>Pickup period: <strong>{data_min:%b %d, %Y} – {data_max:%b %d, %Y}</strong></span>'
    f'<span><strong>{fmt_int(overview["total_rows"])}</strong> source records</span>'
    f'<span>Source: <strong>NYC TLC Yellow Taxi 2025</strong></span>'
    f'</div>',
    unsafe_allow_html=True,
)

st.sidebar.title("Dashboard Filters")
st.sidebar.caption("Filters are applied in DuckDB before results reach the charts.")

if st.sidebar.button("Reset filters", width="stretch"):
    st.session_state["filter_start_date"] = data_min
    st.session_state["filter_end_date"] = data_max
    st.session_state["filter_pickup_zones"] = []
    st.session_state["filter_dropoff_zones"] = []
    st.session_state["filter_payment_types"] = []
    st.session_state["filter_rate_codes"] = []
    st.rerun()

start_date = st.sidebar.date_input(
    "Start date",
    value=data_min,
    min_value=data_min,
    max_value=data_max,
    key="filter_start_date",
)
end_date = st.sidebar.date_input(
    "End date",
    value=data_max,
    min_value=data_min,
    max_value=data_max,
    key="filter_end_date",
)
if start_date > end_date:
    st.sidebar.error("Start date must be on or before end date.")
    st.stop()

pickup_zones = st.sidebar.multiselect(
    "Pickup zone",
    options=options["pickup_zones"],
    format_func=lambda value: f"Zone {value}",
    key="filter_pickup_zones",
)
dropoff_zones = st.sidebar.multiselect(
    "Drop-off zone",
    options=options["dropoff_zones"],
    format_func=lambda value: f"Zone {value}",
    key="filter_dropoff_zones",
)
payment_types = st.sidebar.multiselect(
    "Payment type",
    options=options["payment_types"],
    format_func=lambda value: PAYMENT_LABELS.get(value, "Other"),
    key="filter_payment_types",
)
rate_codes = st.sidebar.multiselect(
    "Rate code",
    options=options["rate_codes"],
    format_func=lambda value: RATECODE_LABELS.get(value, "Other"),
    key="filter_rate_codes",
)

filters = Filters(
    start=start_date.isoformat(),
    end=end_date.isoformat(),
    pickup_zones=tuple(pickup_zones),
    dropoff_zones=tuple(dropoff_zones),
    payment_types=tuple(payment_types),
    rate_codes=tuple(rate_codes),
)

try:
    with st.spinner("Loading key metrics from Hugging Face..."):
        # Backend service exposes KPI summary and hourly pattern separately.
        # The peak period is derived from the weekday/hour counts.
        kpi = service.kpi_summary(filters)
        # find_peak membutuhkan agregasi per hari-dalam-minggu dan jam,
        # bukan agregasi per jam saja. Gunakan dow_hour_counts dari service.
        temporal_counts = service.dow_hour_counts(filters)
        peak = find_peak(temporal_counts)
except Exception as exc:
    st.error(f"Could not load key metrics: {exc}")
    st.stop()

st.subheader("Key Performance Indicators")
metric_cols = st.columns(5)
metric_cols[0].metric("Total Trips", fmt_int(kpi["total_trips"]))
metric_cols[1].metric("Average Fare", _money(kpi["avg_fare"]))
metric_cols[2].metric("Average Distance", _number(kpi["avg_distance"], " mi"))
metric_cols[3].metric("Total Revenue", _money(kpi["total_revenue"]))
metric_cols[4].metric("Peak Travel Period", format_peak(*peak) if peak else "—")

if not kpi["total_trips"]:
    _show_empty()

active_view = st.segmented_control(
    "Analysis view",
    options=[
        "Temporal Analysis",
        "Fare & Distribution",
        "Spatial Mobility",
        "Trip Details",
    ],
    default="Temporal Analysis",
    label_visibility="collapsed",
    key="analysis_view",
)
if not active_view:
    active_view = "Temporal Analysis"

if active_view == "Temporal Analysis":
    st.subheader("Temporal Analysis")
    st.caption("Trip volume by date, hour, and weekday. All summaries use the active filters.")

    daily = service.daily_trend(filters)
    if daily.is_empty():
        _show_empty()
    else:
        daily_pd = _to_pandas(daily)
        daily_fig = go.Figure()
        daily_fig.add_trace(
            go.Scatter(
                x=daily_pd["day"],
                y=daily_pd["trips"],
                name="Daily trips",
                mode="lines",
                line={"color": TAXI_ASPHALT, "width": 2.2},
                fill="tozeroy",
                fillcolor="rgba(245, 197, 24, .22)",
                hovertemplate="%{x|%b %d, %Y}<br>Trips: %{y:,.0f}<extra></extra>",
            )
        )
        daily_fig.add_trace(
            go.Scatter(
                x=daily_pd["day"],
                y=daily_pd["trips_ma"],
                name="7-day moving average",
                mode="lines",
                line={"color": TAXI_RED, "width": 2.5},
                hovertemplate="7-day average: %{y:,.1f}<extra></extra>",
            )
        )
        daily_fig.update_layout(
            title="Daily Trips and 7-Day Moving Average",
            xaxis_title="Pickup date",
            yaxis_title="Trips",
            hovermode="x unified",
            height=390,
            legend={"orientation": "h", "y": 1.12},
        )
        _style_figure(daily_fig)
        st.plotly_chart(daily_fig, width="stretch")

        cumulative_fig = px.area(
            daily_pd,
            x="day",
            y="cum_trips",
            title="Cumulative Trips in Selected Period",
            labels={"day": "Pickup date", "cum_trips": "Cumulative trips"},
        )
        cumulative_fig.update_traces(
            line_color=TAXI_GOLD,
            fillcolor="rgba(245, 197, 24, .24)",
            hovertemplate="%{x|%b %d, %Y}<br>Cumulative trips: %{y:,.0f}<extra></extra>",
        )
        _style_figure(cumulative_fig, height=330)
        st.plotly_chart(cumulative_fig, width="stretch")

    hourly = service.hourly_pattern(filters)
    if hourly.is_empty():
        _show_empty()
    else:
        hourly_pd = _to_pandas(hourly)
        hourly_pd["hour_label"] = hourly_pd["pickup_hour"].map(lambda hour: f"{hour:02d}:00")
        peak_hour = hourly_pd.loc[hourly_pd["trips"].idxmax()]
        left, right = st.columns(2)
        left.metric("Busiest Hour", peak_hour["hour_label"])
        right.metric("Trips at Busiest Hour", fmt_int(peak_hour["trips"]))
        hourly_fig = px.bar(
            hourly_pd,
            x="hour_label",
            y="trips",
            color="trips",
            color_continuous_scale=TAXI_SCALE,
            title="Trips by Pickup Hour",
            labels={"hour_label": "Hour of day", "trips": "Trips"},
        )
        hourly_fig.update_layout(height=360, coloraxis_showscale=False)
        _style_figure(hourly_fig)
        st.plotly_chart(hourly_fig, width="stretch")

    if temporal_counts.is_empty():
        _show_empty()
    else:
        heatmap_pd = _to_pandas(pivot_heatmap(temporal_counts))
        day_labels = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        heatmap_fig = go.Figure(
            go.Heatmap(
                z=heatmap_pd[[str(hour) for hour in range(24)]].to_numpy(),
                x=[f"{hour:02d}:00" for hour in range(24)],
                y=day_labels,
                colorscale=TAXI_SCALE,
                colorbar={"title": "Trips"},
                hovertemplate="%{y}<br>Hour: %{x}<br>Trips: %{z:,.0f}<extra></extra>",
            )
        )
        heatmap_fig.update_layout(
            title="Trip Activity by Weekday and Hour",
            xaxis_title="Pickup hour",
            yaxis_title="Pickup weekday",
            height=380,
        )
        _style_figure(heatmap_fig)
        st.plotly_chart(heatmap_fig, width="stretch")

if active_view == "Fare & Distribution":
    st.subheader("Fare & Distribution")
    st.caption(
        "Fare distribution uses total trip amount from $0 up to (but not including) $100. "
        "Summary statistics include all matching records, including rule-based anomalies."
    )
    fare_bins = service.fare_histogram(filters, bin_width=5, max_fare=100)
    fare_stats = service.distribution_stats(filters, column="total_amount", valid_only=False)
    fare_stats_row = fare_stats.row(0, named=True)

    if not fare_bins.is_empty():
        fare_pd = _to_pandas(fare_bins)
        fare_fig = px.bar(
            fare_pd,
            x="bin_start",
            y="trips",
            custom_data=["bin_end"],
            title="Trip Amount Distribution",
            labels={"bin_start": "Total amount (USD)", "trips": "Trips"},
        )
        fare_fig.update_traces(
            marker_color=TAXI_GOLD,
            hovertemplate="$%{x:.0f}–$%{customdata[0]:.0f}<br>Trips: %{y:,.0f}<extra></extra>",
        )
        fare_fig.update_layout(height=370, bargap=0.05)
        _style_figure(fare_fig)
        st.plotly_chart(fare_fig, width="stretch")
    else:
        _show_empty()

    if fare_stats_row["n"]:
        fare_metrics = st.columns(4)
        fare_metrics[0].metric("Mean Total Amount", _money(fare_stats_row["mean"]))
        fare_metrics[1].metric("Median", _money(fare_stats_row["median"]))
        fare_metrics[2].metric("Minimum", _money(fare_stats_row["min"]))
        fare_metrics[3].metric("Maximum", _money(fare_stats_row["max"]))
        stats_labels = {
            "n": "Records",
            "mean": "Mean",
            "median": "Median",
            "min": "Minimum",
            "q1": "Q1 (25%)",
            "q3": "Q3 (75%)",
            "p95": "95th percentile",
            "max": "Maximum",
            "std": "Standard deviation",
            "iqr": "Interquartile range",
            "lower_fence": "Lower Tukey fence",
            "upper_fence": "Upper Tukey fence",
        }
        with st.expander("Fare statistics details"):
            fare_stats_table = pd.DataFrame(
                {
                    "Measure": list(stats_labels.values()),
                    "Value": [
                        fmt_int(fare_stats_row[key])
                        if key == "n"
                        else _money(fare_stats_row[key])
                        for key in stats_labels
                    ],
                }
            )
            st.dataframe(fare_stats_table, width="stretch", hide_index=True)

    distance_bins = service.distance_histogram(filters, bin_width=2, max_distance=60)
    distance_stats = service.distribution_stats(
        filters, column="trip_distance", valid_only=False
    )
    distance_row = distance_stats.row(0, named=True)
    st.markdown("#### Distance Distribution")
    st.caption("Distance histogram includes non-negative distances below 60 miles.")
    if not distance_bins.is_empty():
        distance_pd = _to_pandas(distance_bins)
        distance_fig = px.bar(
            distance_pd,
            x="bin_start",
            y="trips",
            custom_data=["bin_end"],
            title="Trip Distance Distribution",
            labels={"bin_start": "Distance (miles)", "trips": "Trips"},
        )
        distance_fig.update_traces(
            marker_color=TAXI_ASPHALT,
            hovertemplate="%{x:.0f}–%{customdata[0]:.0f} mi<br>Trips: %{y:,.0f}<extra></extra>",
        )
        distance_fig.update_layout(height=350, bargap=0.05)
        _style_figure(distance_fig)
        st.plotly_chart(distance_fig, width="stretch")
    else:
        _show_empty()
    if distance_row["n"]:
        distance_metrics = st.columns(4)
        distance_metrics[0].metric("Mean Distance", _number(distance_row["mean"], " mi"))
        distance_metrics[1].metric("Median Distance", _number(distance_row["median"], " mi"))
        distance_metrics[2].metric("Minimum", _number(distance_row["min"], " mi"))
        distance_metrics[3].metric("Maximum", _number(distance_row["max"], " mi"))

    st.markdown("#### Anomaly Overview")
    st.caption(
        "Anomaly categories overlap: a single trip may satisfy multiple rules. "
        "The unique-record metric counts each matching trip once."
    )
    anomaly_counts = service.anomaly_summary(filters)
    unique_anomalies = service.anomaly_unique_count(filters)
    anomaly_pd = _to_pandas(anomaly_counts)
    anomaly_metrics = st.columns(2)
    anomaly_metrics[0].metric("Unique Anomalous Trips", fmt_int(unique_anomalies))
    anomaly_metrics[1].metric("Anomaly Categories", str(anomaly_counts.height))
    if unique_anomalies:
        anomaly_fig = px.bar(
            anomaly_pd,
            x="trips",
            y="reason",
            orientation="h",
            color="trips",
            color_continuous_scale=ANOMALY_SCALE,
            title="Trips by Anomaly Rule (categories may overlap)",
            labels={"trips": "Matching records", "reason": "Rule"},
        )
        anomaly_fig.update_layout(height=360, coloraxis_showscale=False)
        _style_figure(anomaly_fig)
        anomaly_fig.update_layout(yaxis={"autorange": "reversed"})
        st.plotly_chart(anomaly_fig, width="stretch")
        st.dataframe(
            anomaly_pd.rename(columns={"reason": "Anomaly rule", "trips": "Matching records"}),
            width="stretch",
            hide_index=True,
        )
        st.markdown("#### Anomaly Details")
        samples = service.anomaly_samples(filters, limit=200)
        if samples.is_empty():
            st.info("No anomalous trip samples were returned.")
        else:
            samples_pd = _to_pandas(samples)
            st.dataframe(samples_pd, width="stretch", hide_index=True)
            st.download_button(
                "Download anomaly sample (CSV)",
                data=samples.write_csv().encode("utf-8-sig"),
                file_name="nyc_taxi_anomaly_sample.csv",
                mime="text/csv",
            )
    else:
        st.success("No trips matched the configured anomaly rules for these filters.")

if active_view == "Spatial Mobility":
    st.subheader("Spatial Mobility")
    st.caption(
        "Zone identifiers are shown as supplied in the trip data. No geographic map is "
        "displayed because no zone-boundary or coordinate dataset is included."
    )
    pickup_rank = service.top_zones(filters, kind="pickup", n=15)
    dropoff_rank = service.top_zones(filters, kind="dropoff", n=15)
    routes = service.top_routes(filters, n=15)

    if pickup_rank.is_empty() and dropoff_rank.is_empty():
        _show_empty()
    else:
        pickup_pd = _to_pandas(pickup_rank).assign(direction="Pickup")
        dropoff_pd = _to_pandas(dropoff_rank).assign(direction="Drop-off")
        left, right = st.columns(2)
        for column, data, heading, color in (
            (left, pickup_pd, "Top 15 Pickup Zones", TAXI_GOLD),
            (right, dropoff_pd, "Top 15 Drop-off Zones", TAXI_ASPHALT),
        ):
            column.markdown(f"#### {heading}")
            if not data.empty:
                zone_fig = px.bar(
                    data.sort_values("trips"),
                    x="trips",
                    y="zone",
                    orientation="h",
                    title=heading,
                    labels={"trips": "Trips", "zone": "Zone ID"},
                )
                zone_fig.update_traces(marker_color=color)
                _style_figure(zone_fig, height=480)
                column.plotly_chart(zone_fig, width="stretch")
            else:
                column.info("No zones match these filters.")

        st.markdown("#### Top 15 Popular Routes")
        if routes.is_empty():
            st.info("No routes match these filters.")
        else:
            routes_pd = _to_pandas(routes)
            route_fig = px.bar(
                routes_pd.sort_values("trips"),
                x="trips",
                y="route",
                orientation="h",
                title="Most Frequent Pickup-to-Drop-off Routes",
                labels={"trips": "Trips", "route": "Route"},
                hover_data={"avg_fare": ":.2f", "avg_distance": ":.2f"},
            )
            route_fig.update_traces(marker_color=TAXI_GOLD)
            _style_figure(route_fig, height=480)
            st.plotly_chart(route_fig, width="stretch")

        st.markdown("#### Mobility Summary")
        zone_summary = pl.concat(
            [
                pickup_rank.with_columns(pl.lit("Pickup").alias("direction")),
                dropoff_rank.with_columns(pl.lit("Drop-off").alias("direction")),
            ],
            how="vertical",
        )
        st.dataframe(_to_pandas(zone_summary), width="stretch", hide_index=True)
        with st.expander("Route summary table"):
            st.dataframe(_to_pandas(routes), width="stretch", hide_index=True)

if active_view == "Trip Details":
    st.subheader("Trip Details")
    st.caption("The query is limited in DuckDB before returning rows to the dashboard.")
    control_cols = st.columns([1, 1, 1])
    record_limit = control_cols[0].select_slider(
        "Maximum records",
        options=[100, 250, 500, 1000, 2500, 5000],
        value=1000,
    )
    order_options = {
        "Pickup time": "tpep_pickup_datetime",
        "Trip distance": "trip_distance",
        "Fare amount": "fare_amount",
        "Total amount": "total_amount",
    }
    order_label = control_cols[1].selectbox("Sort by", list(order_options))
    descending = control_cols[2].selectbox(
        "Sort direction", ["Ascending", "Descending"]
    ) == "Descending"
    details = service.trip_details(
        filters,
        limit=record_limit,
        order_by=order_options[order_label],
        descending=descending,
    )
    if details.is_empty():
        _show_empty()
    else:
        details_pd = _to_pandas(details)
        st.caption(f"Showing {len(details_pd):,} records.")
        st.dataframe(
            details_pd,
            width="stretch",
            hide_index=True,
            column_config={
                "tpep_pickup_datetime": st.column_config.DatetimeColumn(
                    "Pickup time", format="YYYY-MM-DD HH:mm:ss"
                ),
                "tpep_dropoff_datetime": st.column_config.DatetimeColumn(
                    "Drop-off time", format="YYYY-MM-DD HH:mm:ss"
                ),
                "trip_distance": st.column_config.NumberColumn("Distance (mi)", format="%.2f"),
                "fare_amount": st.column_config.NumberColumn("Fare (USD)", format="$%.2f"),
                "tip_amount": st.column_config.NumberColumn("Tip (USD)", format="$%.2f"),
                "total_amount": st.column_config.NumberColumn("Total (USD)", format="$%.2f"),
                "trip_duration_min": st.column_config.NumberColumn("Duration (min)", format="%.2f"),
                "avg_speed_mph": st.column_config.NumberColumn("Average speed (mph)", format="%.2f"),
            },
        )
        st.download_button(
            "Download visible records (CSV)",
            data=details.write_csv().encode("utf-8-sig"),
            file_name="nyc_yellow_taxi_trip_details.csv",
            mime="text/csv",
            width="content",
        )

st.divider()
st.markdown(
    '<div class="taxi-footer">NYC Mobility Analytics Dashboard · '
    "Source: NYC TLC Yellow Taxi Trip Records 2025</div>",
    unsafe_allow_html=True,
)
