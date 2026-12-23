from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import polars as pl
import streamlit as st

from src import service
from src.insights import (
    build_insights,
    describe_quality,
    format_duration,
    kpi_deltas,
    miles_to_km,
    previous_period,
)
from src.transform import find_peak, pivot_heatmap
from src.zones import ZONE_GEOJSON_PATH, zone_label
from src.utils import (
    MAX_DATE,
    MIN_DATE,
    Filters,
    fmt_int,
    fmt_money,
)


MODEL_METRICS_PATH = Path(__file__).resolve().parent / "data" / "model_metrics.json"

TAXI_YELLOW = "#F5C518"
TAXI_GOLD = "#A16207"
TAXI_ASPHALT = "#111827"
TAXI_SLATE = "#374151"
TAXI_MUTED = "#6B7280"
TAXI_RED = "#B91C1C"
TAXI_SCALE = [
    [0.0, "#FFF1A8"],
    [0.35, "#F5C518"],
    [0.7, "#D97706"],
    [1.0, "#7C2D12"],
]
ANOMALY_SCALE = [
    [0.0, "#FFF7ED"],
    [0.5, "#F59E0B"],
    [1.0, "#B91C1C"],
]

st.set_page_config(
    page_title="Dashboard Mobilitas Taksi New York",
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
        color: #374151 !important; font-weight: 700; text-transform: uppercase;
        letter-spacing: .06em; font-size: .72rem;
    }
    div[data-testid="stMetricLabel"] p,
    div[data-testid="stMetricLabel"] > div,
    div[data-testid="stMetricLabel"] * {
        color: #374151 !important;
        opacity: 1 !important;
    }
    div[data-testid="stMetricValue"] { color: var(--taxi-asphalt) !important; font-size: 1.5rem; font-weight: 800; }
    .stApp [data-testid="stCaptionContainer"] { color: #4B5563 !important; }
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
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    '<span class="taxi-badge">Taksi Kuning NYC · Data Perjalanan TLC 2025</span>',
    unsafe_allow_html=True,
)
st.title("Dashboard Mobilitas Taksi New York")
st.markdown(
    '<p class="taxi-subtitle">Pahami pola perjalanan, waktu ramai, biaya, dan '
    "zona mobilitas taksi kuning New York selama 2025.</p>",
    unsafe_allow_html=True,
)


@st.cache_resource(show_spinner="Menghubungkan ke dataset taksi 2025...")
def initialize_dashboard() -> tuple[dict, dict]:
    service.warmup()
    return service.dataset_overview(), service.filter_option_labels()


def _as_date(value: date | datetime | None, fallback: date) -> date:
    if value is None:
        return fallback
    return value.date() if isinstance(value, datetime) else value


def _to_pandas(frame: pl.DataFrame) -> pd.DataFrame:
    return frame.to_pandas()


@st.cache_data
def _load_zone_geojson() -> dict:
    with ZONE_GEOJSON_PATH.open("r", encoding="utf-8") as handle:
        return json.load(handle)


@st.cache_data
def _load_model_metrics() -> dict | None:
    if not MODEL_METRICS_PATH.is_file():
        return None
    try:
        with MODEL_METRICS_PATH.open("r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, json.JSONDecodeError):
        return None


def _model_insight() -> str | None:
    model_metrics = _load_model_metrics()
    if not model_metrics:
        return None
    metrics = model_metrics.get("metrics", {})
    try:
        rmse = float(metrics["rmse"])
        mae = float(metrics["mae"])
        r2 = float(metrics["r2"])
    except (KeyError, TypeError, ValueError):
        return None
    return (
        f"Model {model_metrics.get('model', 'regresi')} memperkirakan total pembayaran "
        f"dengan RMSE ${rmse:.2f}, MAE ${mae:.2f}, dan R² {r2:.2f} "
        f"pada {fmt_int(model_metrics.get('test_rows', 0))} data uji "
        f"(evaluasi global sampel 2025, bukan spesifik filter ini)."
    )


def _money(value: object) -> str:
    if value is None or pd.isna(value):
        return "—"
    return fmt_money(float(value))


def _compact_money(value: object) -> str:
    if value is None or pd.isna(value):
        return "-"
    amount = float(value)
    if abs(amount) >= 1_000_000_000:
        return f"${amount / 1_000_000_000:.2f} Miliar"
    if abs(amount) >= 1_000_000:
        return f"${amount / 1_000_000:.2f} Juta"
    if abs(amount) >= 1_000:
        return f"${amount / 1_000:.1f} Ribu"
    return _money(amount)


def _format_peak_id(dow: int, hour: int) -> str:
    days = ["Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min"]
    return f"{days[int(dow) - 1]} {int(hour):02d}:00-{(int(hour) + 1) % 24:02d}:00"


def _number(value: object, suffix: str = "") -> str:
    if value is None or pd.isna(value):
        return "—"
    return f"{float(value):,.2f}{suffix}"


def _show_empty() -> None:
    st.info("Tidak ada perjalanan yang cocok dengan filter ini. Coba ubah filter di sisi kiri.")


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
        xaxis={
            "gridcolor": "#D6C8A5", "linecolor": "#A78B55", "zerolinecolor": "#C7B98B",
            "title_font": {"color": TAXI_SLATE}, "tickfont": {"color": TAXI_SLATE},
        },
        yaxis={
            "gridcolor": "#D6C8A5", "linecolor": "#A78B55", "zerolinecolor": "#C7B98B",
            "title_font": {"color": TAXI_SLATE}, "tickfont": {"color": TAXI_SLATE},
        },
        legend={"font": {"color": TAXI_SLATE}, "bgcolor": "rgba(0,0,0,0)"},
    )
    if height is not None:
        fig.update_layout(height=height)
    return fig


try:
    overview, options = initialize_dashboard()
except Exception as exc:
    st.error(f"Dataset taksi tidak dapat dimuat: {exc}")
    st.stop()

data_min = MIN_DATE
data_max = MAX_DATE

st.markdown(
    f'<div class="taxi-meta">'
    f'<span>Periode analisis: <strong>{data_min:%d %b %Y} – {data_max:%d %b %Y}</strong></span>'
    f'<span><strong>{fmt_int(overview["total_rows"])}</strong> catatan sumber</span>'
    f'<span>Sumber: <strong>NYC TLC Yellow Taxi 2025</strong></span>'
    f'</div>',
    unsafe_allow_html=True,
)

st.sidebar.title("Filter Analisis")
st.sidebar.caption("Filter diterapkan di DuckDB sebelum data diringkas.")

# Seed widget state once so Streamlit does not receive both a widget default
# and an explicit Session State value on the same run.
_filter_defaults = {
    "filter_start_date": MIN_DATE,
    "filter_end_date": MAX_DATE,
    "filter_pickup_zones": [],
    "filter_dropoff_zones": [],
    "filter_payment_types": [],
    "filter_rate_codes": [],
}
for _key, _default in _filter_defaults.items():
    st.session_state.setdefault(_key, _default)

if st.sidebar.button("Reset filter", width="stretch"):
    st.session_state["filter_start_date"] = MIN_DATE
    st.session_state["filter_end_date"] = MAX_DATE
    st.session_state["filter_pickup_zones"] = []
    st.session_state["filter_dropoff_zones"] = []
    st.session_state["filter_payment_types"] = []
    st.session_state["filter_rate_codes"] = []
    st.rerun()

start_date = st.sidebar.date_input(
    "Tanggal mulai",
    min_value=MIN_DATE,
    max_value=MAX_DATE,
    key="filter_start_date",
)
end_date = st.sidebar.date_input(
    "Tanggal akhir",
    min_value=MIN_DATE,
    max_value=MAX_DATE,
    key="filter_end_date",
)
if start_date > end_date:
    st.sidebar.error("Tanggal mulai harus sebelum atau sama dengan tanggal akhir.")
    st.stop()

pickup_zones = st.sidebar.multiselect(
    "Zona penjemputan",
    options=options["pickup_zones"],
    format_func=zone_label,
    key="filter_pickup_zones",
)
dropoff_zones = st.sidebar.multiselect(
    "Zona tujuan",
    options=options["dropoff_zones"],
    format_func=zone_label,
    key="filter_dropoff_zones",
)
payment_types = st.sidebar.multiselect(
    "Metode pembayaran",
    options=options["payment_types"],
    format_func=lambda value: options["payment_type_labels"].get(value, "Tidak diketahui"),
    key="filter_payment_types",
)
rate_codes = st.sidebar.multiselect(
    "Jenis tarif",
    options=options["rate_codes"],
    format_func=lambda value: options["rate_code_labels"].get(value, "Tidak diketahui"),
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
    with st.spinner("Memuat ringkasan perjalanan..."):
        kpi, temporal_counts = service.kpi_and_peak(filters)
        summary = service.mobility_summary(filters)
        peak = find_peak(temporal_counts)
except Exception as exc:
    st.error(f"Ringkasan perjalanan tidak dapat dimuat: {exc}")
    st.stop()

st.subheader("Ringkasan Perjalanan")
metric_cols = st.columns([1, 1, 1, 1.15, 1.05])
metric_cols[0].metric("Perjalanan normal", fmt_int(summary["normal_trips"]))
metric_cols[1].metric("Rata-rata bayar", _money(summary["avg_total_payment"]))
metric_cols[2].metric("Jarak rata-rata", _number(summary["avg_distance_miles"], " mil"))
metric_cols[3].metric("Total pembayaran", _compact_money(summary["total_revenue"]))
metric_cols[4].metric("Jam ramai", _format_peak_id(*peak) if peak else "-")

st.caption(
    f"{fmt_int(summary['anomalous_trips'])} perjalanan ({summary['anomaly_rate']:.2f}%) "
    "ditandai memiliki data tidak wajar dan tidak digunakan dalam KPI."
)

comparison_kpi = None
try:
    comparison_period = previous_period(filters)
    if date.fromisoformat(comparison_period.start) >= MIN_DATE:
        comparison_kpi = service.kpi_summary(comparison_period)
        deltas = kpi_deltas(summary, comparison_kpi)
        st.caption(
            "Perubahan dari periode sebelumnya: "
            f"perjalanan {deltas['total_trips']:+.1f}%, "
            f"rata-rata pembayaran {deltas['avg_fare']:+.1f}%."
        )
except (ValueError, TypeError, ZeroDivisionError):
    comparison_kpi = None

if not kpi["total_trips"]:
    _show_empty()

if kpi["total_trips"]:
    try:
        insight_top_zone = service.top_zones(filters, kind="pickup", n=1)
        insight_top_route = service.top_routes(filters, n=1)
        insight_lines = build_insights(
            filters,
            kpi,
            temporal_counts,
            previous_kpi=comparison_kpi,
            anomalies=summary["anomalous_trips"],
            top_zone=insight_top_zone,
            top_route=insight_top_route,
            lang="id",
        )
        model_line = _model_insight()
        if model_line:
            insight_lines.append(model_line)
    except Exception:
        insight_lines = []
    if insight_lines:
        st.subheader("Insight Utama")
        with st.container(border=True):
            for insight_line in insight_lines:
                st.markdown(f"- {insight_line}")

active_view = st.segmented_control(
    "Pilih tampilan analisis",
    options=[
        "Pola waktu",
        "Biaya & jarak",
        "Zona & rute",
        "Detail perjalanan",
    ],
    default="Pola waktu",
    label_visibility="collapsed",
    key="analysis_view",
)
if not active_view:
    active_view = "Pola waktu"

if active_view == "Pola waktu":
    st.subheader("Kapan perjalanan paling ramai?")
    st.caption("Jumlah perjalanan berdasarkan tanggal, jam, dan hari dengan filter aktif.")

    grain_labels = {"Harian": "day", "Mingguan": "week", "Bulanan": "month"}
    selected_grain = st.selectbox("Kelompokkan perjalanan", list(grain_labels), index=0)
    grain = grain_labels[selected_grain]
    if grain == "day":
        daily = service.daily_trend(filters)
        trend_label = "7 hari"
    else:
        daily = service.trips_by_period(filters, grain=grain)
        if not daily.is_empty():
            daily = daily.rename({"period": "day"}).with_columns(
                pl.col("trips").cum_sum().alias("cum_trips"),
                pl.col("trips").rolling_mean(window_size=3).alias("trips_ma"),
            )
        trend_label = "3 periode"
    if daily.is_empty():
        _show_empty()
    else:
        daily_pd = _to_pandas(daily)
        daily_fig = go.Figure()
        daily_fig.add_trace(
            go.Scatter(
                x=daily_pd["day"],
                y=daily_pd["trips"],
                name="Perjalanan harian",
                mode="lines",
                line={"color": TAXI_ASPHALT, "width": 2.2},
                fill="tozeroy",
                fillcolor="rgba(245, 197, 24, .22)",
                hovertemplate="%{x|%b %d, %Y}<br>Perjalanan: %{y:,.0f}<extra></extra>",
            )
        )
        daily_fig.add_trace(
            go.Scatter(
                x=daily_pd["day"],
                y=daily_pd["trips_ma"],
                name="Rata-rata bergerak 7 hari",
                mode="lines",
                line={"color": TAXI_RED, "width": 2.5},
                hovertemplate="Rata-rata 7 hari: %{y:,.1f}<extra></extra>",
            )
        )
        daily_fig.update_layout(
            title=f"Perjalanan {selected_grain.lower()} dan rata-rata bergerak {trend_label}",
            xaxis_title="Tanggal penjemputan",
            yaxis_title="Perjalanan",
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
            title="Akumulasi perjalanan pada periode terpilih",
            labels={"day": "Tanggal penjemputan", "cum_trips": "Akumulasi perjalanan"},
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
        left.metric("Jam paling ramai", peak_hour["hour_label"])
        right.metric("Perjalanan pada jam ramai", fmt_int(peak_hour["trips"]))
        hourly_fig = px.bar(
            hourly_pd,
            x="hour_label",
            y="trips",
            color="trips",
            color_continuous_scale=TAXI_SCALE,
            title="Perjalanan berdasarkan jam penjemputan",
            labels={"hour_label": "Jam", "trips": "Perjalanan"},
        )
        hourly_fig.update_layout(height=360, coloraxis_showscale=False)
        _style_figure(hourly_fig)
        st.plotly_chart(hourly_fig, width="stretch")

    if temporal_counts.is_empty():
        _show_empty()
    else:
        heatmap_counts = service.dow_hour_counts(filters)
        heatmap_pd = _to_pandas(pivot_heatmap(heatmap_counts))
        day_labels = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        heatmap_fig = go.Figure(
            go.Heatmap(
                z=heatmap_pd[[str(hour) for hour in range(24)]].to_numpy(),
                x=[f"{hour:02d}:00" for hour in range(24)],
                y=day_labels,
                colorscale=TAXI_SCALE,
            colorbar={"title": "Perjalanan"},
                hovertemplate="%{y}<br>Jam: %{x}<br>Perjalanan: %{z:,.0f}<extra></extra>",
            )
        )
        heatmap_fig.update_layout(
            title="Aktivitas perjalanan berdasarkan hari dan jam",
            xaxis_title="Jam penjemputan",
            yaxis_title="Hari penjemputan",
            height=380,
        )
        _style_figure(heatmap_fig)
        st.plotly_chart(heatmap_fig, width="stretch")

if active_view == "Biaya & jarak":
    st.subheader("Berapa biaya dan jarak perjalanan?")
    st.caption(
        "Distribusi menggunakan total pembayaran dari $0 sampai kurang dari $100. "
        "Statistik menampilkan seluruh catatan yang cocok, termasuk data tidak wajar."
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
            title="Distribusi total pembayaran",
            labels={"bin_start": "Total pembayaran (USD)", "trips": "Perjalanan"},
        )
        fare_fig.update_traces(
            marker_color=TAXI_GOLD,
            hovertemplate="$%{x:.0f}–$%{customdata[0]:.0f}<br>Perjalanan: %{y:,.0f}<extra></extra>",
        )
        fare_fig.update_layout(height=370, bargap=0.05)
        _style_figure(fare_fig)
        st.plotly_chart(fare_fig, width="stretch")
    else:
        _show_empty()

    if fare_stats_row["n"]:
        fare_metrics = st.columns(4)
        fare_metrics[0].metric("Rata-rata pembayaran", _money(fare_stats_row["mean"]))
        fare_metrics[1].metric("Median", _money(fare_stats_row["median"]))
        fare_metrics[2].metric("Minimum", _money(fare_stats_row["min"]))
        fare_metrics[3].metric("Maksimum", _money(fare_stats_row["max"]))
        with st.expander("Detail penting pembayaran"):
            detail_cols = st.columns(4)
            detail_cols[0].metric("Catatan", fmt_int(fare_stats_row["n"]))
            detail_cols[1].metric("Q1 (25%)", _money(fare_stats_row["q1"]))
            detail_cols[2].metric("Q3 (75%)", _money(fare_stats_row["q3"]))
            detail_cols[3].metric("Persentil 95", _money(fare_stats_row["p95"]))
            st.caption(
                f"Rentang tengah 50% perjalanan berada antara {_money(fare_stats_row['q1'])} "
                f"dan {_money(fare_stats_row['q3'])}."
            )

    distance_bins = service.distance_histogram(filters, bin_width=2, max_distance=60)
    distance_stats = service.distribution_stats(
        filters, column="trip_distance", valid_only=False
    )
    distance_row = distance_stats.row(0, named=True)
    st.markdown("#### Distribusi jarak perjalanan")
    st.caption("Grafik menampilkan jarak tidak negatif di bawah 60 mil.")
    if not distance_bins.is_empty():
        distance_pd = _to_pandas(distance_bins)
        distance_fig = px.bar(
            distance_pd,
            x="bin_start",
            y="trips",
            custom_data=["bin_end"],
            title="Distribusi jarak perjalanan",
            labels={"bin_start": "Jarak (mil)", "trips": "Perjalanan"},
        )
        distance_fig.update_traces(
            marker_color=TAXI_ASPHALT,
                hovertemplate="%{x:.0f}–%{customdata[0]:.0f} mil<br>Perjalanan: %{y:,.0f}<extra></extra>",
        )
        distance_fig.update_layout(height=350, bargap=0.05)
        _style_figure(distance_fig)
        st.plotly_chart(distance_fig, width="stretch")
    else:
        _show_empty()
    if distance_row["n"]:
        distance_metrics = st.columns(4)
        distance_metrics[0].metric("Jarak rata-rata", _number(distance_row["mean"], " mil"))
        distance_metrics[1].metric("Median jarak", _number(distance_row["median"], " mil"))
        distance_metrics[2].metric("Minimum", _number(distance_row["min"], " mil"))
        distance_metrics[3].metric("Maksimum", _number(distance_row["max"], " mil"))

    st.markdown("#### Kualitas data perjalanan")
    st.caption(
        "Satu perjalanan dapat memenuhi lebih dari satu aturan. "
        "Jumlah perjalanan tidak wajar tetap dihitung satu kali."
    )
    anomaly_counts = service.anomaly_summary(filters)
    unique_anomalies = service.anomaly_unique_count(filters)
    anomaly_pd = _to_pandas(anomaly_counts)
    anomaly_metrics = st.columns(2)
    anomaly_metrics[0].metric("Perjalanan tidak wajar", fmt_int(unique_anomalies))
    anomaly_metrics[1].metric("Persentase data tidak wajar", f"{summary['anomaly_rate']:.2f}%")
    if unique_anomalies:
        anomaly_fig = px.bar(
            anomaly_pd,
            x="trips",
            y="reason",
            orientation="h",
            color="trips",
            color_continuous_scale=ANOMALY_SCALE,
            title="Perjalanan berdasarkan alasan data tidak wajar",
            labels={"trips": "Catatan yang cocok", "reason": "Alasan"},
        )
        anomaly_fig.update_layout(height=360, coloraxis_showscale=False)
        _style_figure(anomaly_fig)
        anomaly_fig.update_layout(yaxis={"autorange": "reversed"})
        st.plotly_chart(anomaly_fig, width="stretch")
        st.caption("Kategori dapat tumpang tindih; satu perjalanan bisa memenuhi beberapa aturan.")
        samples = service.anomaly_samples(filters, limit=200)
        if samples.is_empty():
            st.info("Tidak ada contoh perjalanan tidak wajar yang dapat ditampilkan.")
        else:
            samples_pd = _to_pandas(samples).rename(
                columns={
                    "tpep_pickup_datetime": "Waktu penjemputan",
                    "tpep_dropoff_datetime": "Waktu tujuan",
                    "PULocationID": "ID zona penjemputan",
                    "DOLocationID": "ID zona tujuan",
                    "trip_distance": "Jarak (mil)",
                    "fare_amount": "Tarif dasar (USD)",
                    "total_amount": "Total pembayaran (USD)",
                    "payment_type": "Kode pembayaran",
                    "RatecodeID": "Kode tarif",
                }
            )
            with st.expander("Lihat contoh data tidak wajar"):
                st.caption("Ditampilkan 20 contoh pertama; seluruh contoh tetap tersedia untuk diunduh.")
                st.dataframe(samples_pd.head(20), width="stretch", hide_index=True)
                st.download_button(
                    "Unduh contoh data tidak wajar (CSV)",
                    data=samples.write_csv().encode("utf-8-sig"),
                    file_name="nyc_taxi_anomaly_sample.csv",
                    mime="text/csv",
                )
    else:
        st.success("Tidak ada perjalanan dengan data tidak wajar pada filter ini.")

    with st.expander("Tentang kualitas dataset"):
        try:
            quality_lines = describe_quality(service.data_quality_report(), lang="id")
            for line in quality_lines:
                st.markdown(f"- {line}")
        except Exception as exc:
            st.info(f"Ringkasan kualitas data belum tersedia: {exc}")

    model_metrics = _load_model_metrics()
    if model_metrics:
        metrics = model_metrics.get("metrics", {})
        with st.expander("Model prediksi total pembayaran (analitik lanjutan)"):
            model_cols = st.columns(3)
            model_cols[0].metric("RMSE (USD)", _money(metrics.get("rmse")))
            model_cols[1].metric("MAE (USD)", _money(metrics.get("mae")))
            model_cols[2].metric("R²", _number(metrics.get("r2")))
            st.caption(
                f"Model {model_metrics.get('model', '-')} memprediksi "
                f"{model_metrics.get('target', 'total_amount')} dari fitur perjalanan; "
                f"evaluasi pada {fmt_int(model_metrics.get('test_rows', 0))} data uji "
                f"dari {fmt_int(model_metrics.get('sample_rows', 0))} sampel."
            )

if active_view == "Zona & rute":
    st.subheader("Dari mana dan ke mana orang bepergian?")
    st.caption(
        "Nama zona dan borough digunakan agar lokasi lebih mudah dipahami. "
        "Peta choropleth menampilkan agregat per zona dari geometri resmi TLC, bukan lokasi individual."
    )
    pickup_rank = service.top_zones(filters, kind="pickup", n=15)
    dropoff_rank = service.top_zones(filters, kind="dropoff", n=15)
    routes = service.top_routes(filters, n=15)

    map_controls = st.columns(2)
    map_kind_label = map_controls[0].selectbox(
        "Tampilkan lokasi",
        ["Penjemputan", "Tujuan"],
        key="map_kind",
    )
    map_metric_labels = {
        "Jumlah perjalanan": "trips",
        "Rata-rata pembayaran": "avg_fare",
        "Rata-rata jarak": "avg_distance",
        "Total pembayaran": "revenue",
    }
    map_metric_label = map_controls[1].selectbox(
        "Warna peta berdasarkan",
        list(map_metric_labels),
        key="map_metric",
    )
    map_kind = "pickup" if map_kind_label == "Penjemputan" else "dropoff"
    map_data = service.top_zones(filters, kind=map_kind, n=None)
    if not map_data.is_empty() and ZONE_GEOJSON_PATH.is_file():
        try:
            map_pd = _to_pandas(map_data)
            map_metric = map_metric_labels[map_metric_label]
            map_fig = px.choropleth_map(
                map_pd,
                geojson=_load_zone_geojson(),
                locations="zone_id",
                featureidkey="properties.locationid",
                color=map_metric,
                color_continuous_scale=TAXI_SCALE,
                hover_name="zone",
                hover_data={
                    "zone_id": True,
                    "borough": True,
                    "trips": ":,.0f",
                    "share_of_selection": ":.2f",
                    "avg_fare": ":.2f",
                    "avg_distance": ":.2f",
                    map_metric: ":.2f",
                },
                labels={
                    "zone_id": "ID zona",
                    "borough": "Borough",
                    "trips": "Perjalanan",
                    "share_of_selection": "Kontribusi (%)",
                    "avg_fare": "Rata-rata pembayaran",
                    "avg_distance": "Rata-rata jarak (mil)",
                    "revenue": "Total pembayaran",
                    "color": map_metric_label,
                },
                center={"lat": 40.72, "lon": -73.95},
                zoom=9.2,
                map_style="carto-positron",
                title=f"{map_metric_label} berdasarkan zona {map_kind_label.lower()}",
            )
            map_fig.update_layout(height=560, margin={"l": 0, "r": 0, "t": 55, "b": 0})
            st.plotly_chart(map_fig, width="stretch")
            st.caption("Warna yang lebih gelap menunjukkan nilai yang lebih tinggi pada zona tersebut.")
        except Exception as exc:
            st.info(f"Peta zona belum dapat ditampilkan: {exc}")
    elif not ZONE_GEOJSON_PATH.is_file():
        st.info("File geometri zona belum tersedia. Jalankan downloader zona terlebih dahulu.")

    if pickup_rank.is_empty() and dropoff_rank.is_empty():
        _show_empty()
    else:
        pickup_pd = _to_pandas(pickup_rank).assign(direction="Penjemputan")
        dropoff_pd = _to_pandas(dropoff_rank).assign(direction="Tujuan")
        left, right = st.columns(2)
        for column, data, heading, color in (
            (left, pickup_pd, "15 zona penjemputan teratas", TAXI_GOLD),
            (right, dropoff_pd, "15 zona tujuan teratas", TAXI_ASPHALT),
        ):
            column.markdown(f"#### {heading}")
            if not data.empty:
                zone_fig = px.bar(
                    data.sort_values("trips"),
                    x="trips",
                    y="zone",
                    orientation="h",
                    title=heading,
                    labels={"trips": "Perjalanan", "zone": "Zona"},
                )
                zone_fig.update_traces(marker_color=color)
                _style_figure(zone_fig, height=480)
                column.plotly_chart(zone_fig, width="stretch")
            else:
                column.info("Tidak ada zona yang cocok dengan filter ini.")

        st.markdown("#### 15 rute yang paling sering digunakan")
        if routes.is_empty():
            st.info("Tidak ada rute yang cocok dengan filter ini.")
        else:
            routes_pd = _to_pandas(routes)
            route_fig = px.bar(
                routes_pd.sort_values("trips"),
                x="trips",
                y="route",
                orientation="h",
                title="Rute penjemputan ke tujuan yang paling sering",
                labels={"trips": "Perjalanan", "route": "Rute"},
                hover_data={"avg_fare": ":.2f", "avg_distance": ":.2f"},
            )
            route_fig.update_traces(marker_color=TAXI_GOLD)
            _style_figure(route_fig, height=480)
            st.plotly_chart(route_fig, width="stretch")

        st.markdown("#### Ringkasan cepat")
        summary_cols = st.columns(2)
        for column, frame, title in (
            (summary_cols[0], pickup_rank, "Zona penjemputan utama"),
            (summary_cols[1], dropoff_rank, "Zona tujuan utama"),
        ):
            lines = [f"**{title}**"]
            for index, row in enumerate(frame.head(5).iter_rows(named=True), start=1):
                share = float(row["share_of_selection"] or 0)
                lines.append(f"{index}. **{row['zone']}** — {int(row['trips']):,} perjalanan ({share:.1f}%)")
            column.markdown("\n\n".join(lines))

        if not routes.is_empty():
            st.markdown("#### Rute utama")
            route_lines = []
            for index, row in enumerate(routes.head(5).iter_rows(named=True), start=1):
                share = float(row["share_of_selection"] or 0)
                route_lines.append(f"{index}. **{row['route']}** — {int(row['trips']):,} perjalanan ({share:.1f}%)")
            st.markdown("\n\n".join(route_lines))

if active_view == "Detail perjalanan":
    st.subheader("Detail perjalanan")
    st.caption("Jumlah baris dibatasi di DuckDB sebelum dikirim ke dashboard.")
    control_cols = st.columns([1, 1, 1])
    record_limit = control_cols[0].select_slider(
        "Maksimum catatan",
        options=[100, 250, 500, 1000, 2500, 5000],
        value=1000,
    )
    order_options = {
        "Waktu penjemputan": "tpep_pickup_datetime",
        "Jarak perjalanan": "trip_distance",
        "Tarif dasar": "fare_amount",
        "Total pembayaran": "total_amount",
    }
    order_label = control_cols[1].selectbox("Urutkan berdasarkan", list(order_options))
    descending = control_cols[2].selectbox(
        "Arah urutan", ["Terkecil ke terbesar", "Terbesar ke terkecil"]
    ) == "Terbesar ke terkecil"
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
        details_display = details_pd.rename(
            columns={
                "PULocationID": "ID zona penjemputan",
                "DOLocationID": "ID zona tujuan",
                "RatecodeID": "Kode tarif",
                "payment_type": "Kode pembayaran",
                "passenger_count": "Jumlah penumpang",
            }
        )
        details_display["Durasi manusiawi"] = details_pd["trip_duration_min"].apply(
            lambda value: format_duration(value, lang="id")
        )
        details_display["Jarak (km)"] = details_pd["trip_distance"].apply(miles_to_km)
        st.caption(f"Menampilkan {len(details_pd):,} catatan.")
        st.dataframe(
            details_display,
            width="stretch",
            hide_index=True,
            column_config={
                "tpep_pickup_datetime": st.column_config.DatetimeColumn(
                    "Waktu penjemputan", format="YYYY-MM-DD HH:mm:ss"
                ),
                "tpep_dropoff_datetime": st.column_config.DatetimeColumn(
                    "Waktu tujuan", format="YYYY-MM-DD HH:mm:ss"
                ),
                "trip_distance": st.column_config.NumberColumn("Jarak (mil)", format="%.2f"),
                "fare_amount": st.column_config.NumberColumn("Tarif dasar (USD)", format="$%.2f"),
                "tip_amount": st.column_config.NumberColumn("Tip (USD)", format="$%.2f"),
                "total_amount": st.column_config.NumberColumn("Total pembayaran (USD)", format="$%.2f"),
                "trip_duration_min": st.column_config.NumberColumn("Durasi (menit)", format="%.2f"),
                "avg_speed_mph": st.column_config.NumberColumn("Kecepatan rata-rata (mil/jam)", format="%.2f"),
                "Durasi manusiawi": st.column_config.TextColumn("Durasi"),
                "Jarak (km)": st.column_config.NumberColumn("Jarak (km)", format="%.2f"),
                "pickup_zone": st.column_config.TextColumn("Zona penjemputan"),
                "pickup_borough": st.column_config.TextColumn("Borough penjemputan"),
                "dropoff_zone": st.column_config.TextColumn("Zona tujuan"),
                "dropoff_borough": st.column_config.TextColumn("Borough tujuan"),
                "payment_label": st.column_config.TextColumn("Metode pembayaran"),
                "rate_code_label": st.column_config.TextColumn("Jenis tarif"),
                "ID zona penjemputan": st.column_config.NumberColumn("ID zona penjemputan"),
                "ID zona tujuan": st.column_config.NumberColumn("ID zona tujuan"),
                "Kode tarif": st.column_config.NumberColumn("Kode tarif"),
                "Kode pembayaran": st.column_config.NumberColumn("Kode pembayaran"),
                "Jumlah penumpang": st.column_config.NumberColumn("Jumlah penumpang"),
            },
        )
        st.download_button(
            "Unduh catatan yang terlihat (CSV)",
            data=details_display.to_csv(index=False).encode("utf-8-sig"),
            file_name="nyc_yellow_taxi_trip_details.csv",
            mime="text/csv",
            width="content",
        )

st.divider()
st.markdown(
    '<div class="taxi-footer">Dashboard Mobilitas Taksi New York · '
    "Sumber: Data Perjalanan Taksi Kuning NYC 2025</div>",
    unsafe_allow_html=True,
)
