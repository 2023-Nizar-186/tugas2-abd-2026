from __future__ import annotations
import streamlit as st
from src import queries
from src.insights import data_quality_report as _data_quality_report

_cache = st.cache_data(
    ttl=3600,
    show_spinner="Loading data from Hugging Face...",
    max_entries=128,
)

dataset_overview = _cache(queries.dataset_overview)
filter_options = _cache(queries.filter_options)
filter_option_labels = _cache(queries.filter_option_labels)
kpi_summary = _cache(queries.kpi_summary)
mobility_summary = _cache(queries.mobility_summary)
kpi_and_peak = _cache(queries.kpi_and_peak)
trips_by_period = _cache(queries.trips_by_period)
daily_trend = _cache(queries.daily_trend)
hourly_pattern = _cache(queries.hourly_pattern)
dow_hour_counts = _cache(queries.dow_hour_counts)
fare_histogram = _cache(queries.fare_histogram)
distribution_stats = _cache(queries.distribution_stats)
distance_histogram = _cache(queries.distance_histogram)
anomaly_summary = _cache(queries.anomaly_summary)
anomaly_unique_count = _cache(queries.anomaly_unique_count)
anomaly_samples = _cache(queries.anomaly_samples)
data_quality_report = _cache(_data_quality_report)
top_zones = _cache(queries.top_zones)
top_routes = _cache(queries.top_routes)
trip_details = _cache(queries.trip_details)


@st.cache_resource
def warmup() -> bool:
    queries.get_connection()
    return True
