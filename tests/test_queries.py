"""Tes backend dengan data sintetis berskema NYC Yellow Taxi (tanpa unduh data asli).

Jalankan dari root repo:  python -m pytest -q
"""

import random
from datetime import datetime, timedelta

import polars as pl
import pytest

from src import queries as q
from src.transform import (
    ANOMALY_LABELS,
    clean_trips,
    find_peak,
    flag_anomalies,
    pivot_heatmap,
)
from src.utils import Filters
from src.zones import zone_label

ALL = Filters("2025-01-01", "2025-12-31")
JAN = Filters("2025-01-01", "2025-01-31")


def _make_rows(n: int = 3000) -> list[dict]:
    rng = random.Random(42)
    rows = []
    for i in range(n):
        month = 1 if i % 2 == 0 else 2
        pickup = datetime(2025, month, rng.randint(1, 28), rng.randint(0, 23),
                          rng.randint(0, 59), rng.randint(0, 59))
        dist = round(rng.uniform(0.3, 20), 2)
        fare = round(3 + 2.5 * dist, 2)
        rows.append({
            "VendorID": rng.choice([1, 2]),
            "tpep_pickup_datetime": pickup,
            "tpep_dropoff_datetime": pickup + timedelta(minutes=rng.randint(3, 60)),
            "passenger_count": rng.randint(1, 4),
            "trip_distance": dist,
            "RatecodeID": rng.choice([1, 1, 1, 2]),
            "PULocationID": rng.randint(1, 20),
            "DOLocationID": rng.randint(1, 20),
            "payment_type": rng.choice([1, 2]),
            "fare_amount": fare,
            "tip_amount": round(fare * 0.1, 2),
            "total_amount": round(fare + 1.5, 2),
        })
    # Suntik satu anomali per aturan
    rows[0]["total_amount"] = -10.0
    rows[1]["trip_distance"] = 0.0
    rows[2]["tpep_dropoff_datetime"] = rows[2]["tpep_pickup_datetime"] - timedelta(minutes=5)
    rows[3]["tpep_dropoff_datetime"] = rows[3]["tpep_pickup_datetime"] + timedelta(hours=30)
    rows[4]["trip_distance"] = 150.0
    rows[5]["total_amount"] = 900.0
    return rows


@pytest.fixture(scope="module")
def raw(tmp_path_factory):
    data_dir = tmp_path_factory.mktemp("data")
    df = pl.DataFrame(_make_rows())
    for month in (1, 2):
        part = df.filter(pl.col("tpep_pickup_datetime").dt.month() == month)
        part.write_parquet(data_dir / f"yellow_tripdata_2025-{month:02d}.parquet")
    mp = pytest.MonkeyPatch()
    mp.setenv("ABD_DATA_DIR", str(data_dir))
    mp.setenv("ABD_MONTHS", "1,2")
    q.reset_connection()
    yield df
    q.reset_connection()
    mp.undo()


def test_overview(raw):
    overview = q.dataset_overview()
    assert overview["total_rows"] == raw.height
    assert overview["min_pickup"] == raw["tpep_pickup_datetime"].min()
    assert overview["max_pickup"] == raw["tpep_pickup_datetime"].max()


def test_filter_options(raw):
    options = q.filter_options()
    assert options["payment_types"] == sorted(raw["payment_type"].drop_nulls().unique().to_list())
    assert options["rate_codes"] == sorted(raw["RatecodeID"].drop_nulls().unique().to_list())
    assert options["pickup_zones"] == sorted(raw["PULocationID"].drop_nulls().unique().to_list())
    assert options["dropoff_zones"] == sorted(raw["DOLocationID"].drop_nulls().unique().to_list())


def test_kpi_excludes_anomalies_by_default(raw):
    valid = flag_anomalies(raw).filter(~pl.col("is_anomaly"))
    assert q.kpi_summary(ALL)["total_trips"] == valid.height
    assert q.kpi_summary(ALL, valid_only=False)["total_trips"] == raw.height
    assert q.kpi_summary(ALL)["avg_fare"] == pytest.approx(valid["total_amount"].mean())


def test_kpi_and_peak_matches_individual_queries(raw):
    kpi, counts = q.kpi_and_peak(ALL)
    expected_kpi = q.kpi_summary(ALL)
    expected_counts = q.dow_hour_counts(ALL)
    assert kpi["total_trips"] == expected_kpi["total_trips"]
    assert kpi["avg_fare"] == pytest.approx(expected_kpi["avg_fare"])
    assert kpi["avg_distance"] == pytest.approx(expected_kpi["avg_distance"])
    assert kpi["total_revenue"] == pytest.approx(expected_kpi["total_revenue"])
    assert counts.height == expected_counts.height
    assert counts["trips"].sum() == expected_counts["trips"].sum()
    assert find_peak(counts) == find_peak(expected_counts)


def test_uses_precomputed_anomaly_flag(tmp_path, monkeypatch):
    flagged = flag_anomalies(pl.DataFrame(_make_rows()))
    flagged.write_parquet(tmp_path / "yellow_tripdata_2025-01.parquet")
    monkeypatch.setenv("ABD_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("ABD_MONTHS", "1")
    q.reset_connection()
    try:
        assert q._has_precomputed_anomaly() is True
        assert q.kpi_summary(ALL)["total_trips"] == int((~flagged["is_anomaly"]).sum())
        assert q.anomaly_unique_count(ALL) == int(flagged["is_anomaly"].sum())
        assert q.anomaly_samples(ALL, limit=50).height == int(flagged["is_anomaly"].sum())
    finally:
        q.reset_connection()


def test_sql_anomaly_rules_match_polars(raw):
    flagged = flag_anomalies(raw)
    summary = dict(q.anomaly_summary(ALL).iter_rows())
    assert set(summary) == set(ANOMALY_LABELS)
    for label in ANOMALY_LABELS:
        expected = flagged.filter(pl.col("anomaly_reason").str.contains(label, literal=True)).height
        assert summary[label] == expected, label
        assert summary[label] >= 1  # tiap aturan memang terpicu data uji


def test_anomaly_samples(raw):
    sample = q.anomaly_samples(ALL, limit=50)
    assert sample.height == flag_anomalies(raw)["is_anomaly"].sum()
    assert sample["is_anomaly"].all()


def test_unique_anomaly_count_and_distance_histogram(raw):
    flagged = flag_anomalies(raw)
    assert q.anomaly_unique_count(ALL) == flagged["is_anomaly"].sum()
    histogram = q.distance_histogram(ALL, bin_width=5, max_distance=100)
    assert (histogram["bin_end"] - histogram["bin_start"]).unique().to_list() == [5.0]


def test_clean_trips(raw):
    assert clean_trips(raw).height == raw.height - flag_anomalies(raw)["is_anomaly"].sum()


def test_filters_dates_and_zones(raw):
    valid = flag_anomalies(raw).filter(~pl.col("is_anomaly"))
    jan = valid.filter(pl.col("tpep_pickup_datetime").dt.month() == 1)
    assert q.kpi_summary(JAN)["total_trips"] == jan.height
    f = JAN._replace(pickup_zones=(1, 2), payment_types=(1,))
    exp = jan.filter(pl.col("PULocationID").is_in([1, 2]) & (pl.col("payment_type") == 1)).height
    assert q.kpi_summary(f)["total_trips"] == exp


def test_empty_result_is_safe(raw):
    f = Filters("2025-12-01", "2025-12-31")
    assert q.kpi_summary(f)["total_trips"] == 0
    empty_kpi, empty_counts = q.kpi_and_peak(f)
    assert empty_kpi["total_trips"] == 0
    assert empty_kpi["avg_fare"] == 0
    assert empty_counts.is_empty()
    assert q.dow_hour_counts(f).is_empty()
    assert pivot_heatmap(q.dow_hour_counts(f)).shape == (7, 25)
    assert find_peak(q.dow_hour_counts(f)) is None
    assert q.fare_histogram(f).is_empty()
    assert q.distance_histogram(f).is_empty()
    assert q.distribution_stats(f).row(0, named=True)["n"] == 0
    assert q.anomaly_unique_count(f) == 0
    assert q.top_zones(f, kind="pickup").is_empty()
    assert q.top_routes(f).is_empty()
    assert q.trip_details(f).is_empty()


def test_daily_trend_window_functions(raw):
    df = q.daily_trend(ALL, window=7)
    assert df["day"].is_sorted()
    assert df["cum_trips"][-1] == q.kpi_summary(ALL)["total_trips"]
    assert {"trips_ma", "avg_fare_ma"} <= set(df.columns)


def test_trips_by_period_grains(raw):
    assert q.trips_by_period(ALL, "month").height == 2
    assert q.trips_by_period(ALL, "hour")["trips"].sum() == q.kpi_summary(ALL)["total_trips"]


def test_heatmap_and_peak(raw):
    counts = q.dow_hour_counts(ALL)
    wide = pivot_heatmap(counts)
    assert wide.shape == (7, 25)
    assert sum(wide.select(pl.exclude("pickup_dow")).sum_horizontal()) == counts["trips"].sum()
    dow, hour = find_peak(counts)
    assert wide.filter(pl.col("pickup_dow") == dow)[str(hour)][0] == counts["trips"].max()


def test_top_zones_and_routes(raw):
    z = q.top_zones(ALL, "pickup", n=5)
    assert z.height == 5 and z["trips"].is_sorted(descending=True)
    assert z["zone"][0] == zone_label(z["zone_id"][0])
    assert q.top_zones(ALL, "dropoff", n=None).height <= 20
    r = q.top_routes(ALL, n=3)
    assert r.height == 3 and "→" in r["route"][0]


def test_histogram_and_distribution(raw):
    h = q.fare_histogram(ALL, bin_width=10, max_fare=100)
    assert (h["bin_end"] - h["bin_start"]).unique().to_list() == [10.0]
    s = q.distribution_stats(ALL, "trip_distance").row(0, named=True)
    assert s["min"] <= s["q1"] <= s["median"] <= s["q3"] <= s["max"]
    assert s["max"] == 150.0  # outlier tetap terlihat (valid_only=False)
    assert s["upper_fence"] < s["max"]


def test_trip_details(raw):
    d = q.trip_details(ALL, limit=25, order_by="total_amount", descending=True)
    assert d.height == 25 and d["total_amount"][0] == 900.0
    assert {"trip_duration_min", "payment_label", "avg_speed_mph"} <= set(d.columns)
    csv_lines = d.write_csv().splitlines()
    assert len(csv_lines) == d.height + 1
    assert csv_lines[0].startswith("tpep_pickup_datetime,")


def test_rejects_unsafe_input(raw):
    with pytest.raises(ValueError):
        q.trips_by_period(ALL, "day'); DROP TABLE trips; --")
    with pytest.raises(ValueError):
        q.top_zones(ALL, "PULocationID; --")
    with pytest.raises(ValueError):
        q.trip_details(ALL, order_by="total_amount; --")
    with pytest.raises(ValueError):
        q.kpi_summary(ALL._replace(pickup_zones=("1) OR (1=1",)))
