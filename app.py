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

st.set_page_config(
    page_title="NYC Mobility Analytics Dashboard",
    page_icon="NYC",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .stApp { background: #f4f7fb; color: #17243b; }
    .block-container { max-width: 1540px; padding-top: 1.6rem; padding-bottom: 2rem; }
    section[data-testid="stSidebar"] { background: #fff; border-right: 1px solid #e2e8f0; }
    div[data-testid="stMetric"] {
        background: #fff; border: 1px solid #e2e8f0; border-radius: 12px;
        padding: 16px 18px; box-shadow: 0 2px 8px rgba(15, 23, 42, .04);
    }
    div[data-testid="stMetricLabel"] { color: #64748b; font-weight: 600; }
    div[data-testid="stMetricValue"] { color: #14213d; font-size: 1.65rem; }
    button[data-baseweb="tab"] { font-weight: 600; }
    </style>
    """,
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


try:
    overview, options = initialize_dashboard()
except Exception as exc:
    st.error(f"Could not initialize the taxi dataset: {exc}")
    st.stop()

data_min = _as_date(overview["min_pickup"], MIN_DATE)
data_max = _as_date(overview["max_pickup"], MAX_DATE)
if data_max < data_min:
    data_min, data_max = MIN_DATE, MAX_DATE

st.title("NYC Mobility Analytics Dashboard")
st.markdown(
    "Explore travel demand, fares, and taxi-zone mobility from the "
    "NYC Yellow Taxi Trip Records."
)
st.caption(
    f"Available pickup period: **{data_min:%b %d, %Y} – {data_max:%b %d, %Y}**"
    f" · {fmt_int(overview['total_rows'])} source records"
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

kpi = service.kpi_summary(filters)
temporal_counts = service.dow_hour_counts(filters)
peak = find_peak(temporal_counts)

st.subheader("Key Performance Indicators")
metric_cols = st.columns(5)
metric_cols[0].metric("Total Trips", fmt_int(kpi["total_trips"]))
metric_cols[1].metric("Average Fare", _money(kpi["avg_fare"]))
metric_cols[2].metric("Average Distance", _number(kpi["avg_distance"], " mi"))
metric_cols[3].metric("Total Revenue", _money(kpi["total_revenue"]))
metric_cols[4].metric("Peak Travel Period", format_peak(*peak) if peak else "—")

if not kpi["total_trips"]:
    _show_empty()

tab_temporal, tab_fare, tab_spatial, tab_details = st.tabs(
    ["Temporal Analysis", "Fare & Distribution", "Spatial Mobility", "Trip Details"]
)

with tab_temporal:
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
                line={"color": "#2563eb", "width": 2},
                fill="tozeroy",
                fillcolor="rgba(37, 99, 235, .10)",
                hovertemplate="%{x|%b %d, %Y}<br>Trips: %{y:,.0f}<extra></extra>",
            )
        )
        daily_fig.add_trace(
            go.Scatter(
                x=daily_pd["day"],
                y=daily_pd["trips_ma"],
                name="7-day moving average",
                mode="lines",
                line={"color": "#f97316", "width": 2.5},
                hovertemplate="7-day average: %{y:,.1f}<extra></extra>",
            )
        )
        daily_fig.update_layout(
            title="Daily Trips and 7-Day Moving Average",
            xaxis_title="Pickup date",
            yaxis_title="Trips",
            hovermode="x unified",
            template="plotly_white",
            height=390,
            margin={"l": 15, "r": 15, "t": 55, "b": 15},
            legend={"orientation": "h", "y": 1.12},
        )
        st.plotly_chart(daily_fig, width="stretch")

        cumulative_fig = px.area(
            daily_pd,
            x="day",
            y="cum_trips",
            title="Cumulative Trips in Selected Period",
            labels={"day": "Pickup date", "cum_trips": "Cumulative trips"},
        )
        cumulative_fig.update_traces(
            line_color="#16a34a",
            hovertemplate="%{x|%b %d, %Y}<br>Cumulative trips: %{y:,.0f}<extra></extra>",
        )
        cumulative_fig.update_layout(template="plotly_white", height=330)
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
            color_continuous_scale="Blues",
            title="Trips by Pickup Hour",
            labels={"hour_label": "Hour of day", "trips": "Trips"},
        )
        hourly_fig.update_layout(
            template="plotly_white", height=360, coloraxis_showscale=False
        )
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
                colorscale="Blues",
                colorbar={"title": "Trips"},
                hovertemplate="%{y}<br>Hour: %{x}<br>Trips: %{z:,.0f}<extra></extra>",
            )
        )
        heatmap_fig.update_layout(
            title="Trip Activity by Weekday and Hour",
            xaxis_title="Pickup hour",
            yaxis_title="Pickup weekday",
            template="plotly_white",
            height=380,
            margin={"l": 15, "r": 15, "t": 55, "b": 15},
        )
        st.plotly_chart(heatmap_fig, width="stretch")

with tab_fare:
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
            marker_color="#2563eb",
            hovertemplate="$%{x:.0f}–$%{customdata[0]:.0f}<br>Trips: %{y:,.0f}<extra></extra>",
        )
        fare_fig.update_layout(template="plotly_white", height=370, bargap=0.05)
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
            marker_color="#0f766e",
            hovertemplate="%{x:.0f}–%{customdata[0]:.0f} mi<br>Trips: %{y:,.0f}<extra></extra>",
        )
        distance_fig.update_layout(template="plotly_white", height=350, bargap=0.05)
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
            color_continuous_scale="OrRd",
            title="Trips by Anomaly Rule (categories may overlap)",
            labels={"trips": "Matching records", "reason": "Rule"},
        )
        anomaly_fig.update_layout(
            template="plotly_white",
            height=360,
            coloraxis_showscale=False,
            yaxis={"autorange": "reversed"},
        )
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

with tab_spatial:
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
            (left, pickup_pd, "Top 15 Pickup Zones", "#2563eb"),
            (right, dropoff_pd, "Top 15 Drop-off Zones", "#0f766e"),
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
                zone_fig.update_layout(template="plotly_white", height=480)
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
            route_fig.update_layout(template="plotly_white", height=480)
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

with tab_details:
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
st.caption("NYC Mobility Analytics Dashboard · Source: NYC TLC Yellow Taxi Trip Records 2025")
