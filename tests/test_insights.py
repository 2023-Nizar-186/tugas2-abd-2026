"""Tes teks/konteks ramah manusia. Bagian murni tidak butuh database."""

from datetime import datetime

import duckdb
import polars as pl
import pytest

from src import insights as ins
from src import queries as q
from src.transform import flag_anomalies
from src.utils import Filters
from tests.test_queries import _make_rows

F = Filters("2025-03-01", "2025-03-31")
KPI = {"total_trips": 1000, "avg_fare": 20.0, "avg_distance": 3.0, "total_revenue": 20000.0}
COUNTS = pl.DataFrame(
    {
        "pickup_dow": [5, 5, 1, 6],
        "pickup_hour": [18, 4, 9, 23],
        "trips": [400, 10, 300, 290],
    }
)


def test_previous_period_same_length():
    prev = ins.previous_period(F)
    assert (prev.start, prev.end) == ("2025-01-29", "2025-02-28")
    assert ins.previous_period(F._replace(pickup_zones=(1,))).pickup_zones == (1,)
    one_day = ins.previous_period(Filters("2025-05-10", "2025-05-10"))
    assert one_day.start == one_day.end == "2025-05-09"


def test_kpi_deltas_and_labels():
    prev = {**KPI, "total_trips": 800, "avg_fare": 25.0}
    d = ins.kpi_deltas(KPI, prev)
    assert d["total_trips"] == pytest.approx(25.0)
    assert d["avg_fare"] == pytest.approx(-20.0)
    assert ins.delta_label(d["total_trips"]) == "+25.0%"
    assert ins.delta_label(d["avg_fare"]) == "-20.0%"
    assert ins.delta_label(None) is None
    assert set(ins.kpi_deltas(KPI, None).values()) == {None}
    assert set(ins.kpi_deltas(KPI, {**KPI, "total_trips": 0}).values()) == {None}


def test_human_labels():
    assert ins.describe_peak(5, 16, "id") == "Jumat sore (16:00–17:00)"
    assert ins.describe_peak(5, 18, "id") == "Jumat malam (18:00–19:00)"
    assert ins.describe_peak(7, 23, "en") == "Sunday evening (23:00–00:00)"
    assert ins.describe_peak(1, 2, "en").startswith("Monday late night")
    assert ins.human_number(1_234_567, "en") == "1.2 million"
    assert ins.human_number(1_234_567, "id") == "1,2 juta"
    assert ins.human_number(12_000, "en") == "12 thousand"
    assert ins.human_number(950, "en") == "950"
    assert ins.format_duration(65, "id") == "1 jam 5 menit"
    assert ins.format_duration(42, "en") == "42 min"
    assert ins.miles_to_km(1) == pytest.approx(1.609344)
    with pytest.raises(ValueError):
        ins.describe_peak(1, 1, "fr")


def test_build_insights_english_and_indonesian():
    prev = {**KPI, "total_trips": 1250, "avg_fare": 19.0}
    zone = pl.DataFrame({"zone": ["Zone 132"], "trips": [250]})
    route = pl.DataFrame({"route": ["Zone 132 → Zone 230"], "trips": [80]})
    en = ins.build_insights(F, KPI, COUNTS, prev, anomalies=20, top_zone=zone, top_route=route)
    text = "\n".join(en)
    assert "Friday evening (18:00–19:00)" in text and "40.0%" in text
    assert "04:00" in text  # jam paling sepi
    assert "Weekends account for 29.0%" in text
    assert "20.0% lower" in text and "5.3% higher" in text
    assert "Zone 132" in text and "→" in text
    assert "20 trips (2.0%)" in text
    idn = "\n".join(
        ins.build_insights(F, KPI, COUNTS, prev, anomalies=20, top_zone=zone, lang="id")
    )
    assert "Jumat malam" in idn and "lebih rendah" in idn and "40,0%" in idn


def test_build_insights_edge_cases():
    assert ins.build_insights(F, {"total_trips": 0}, COUNTS) == ["No trips match the current filters."]
    short = ins.build_insights(Filters("2025-03-01", "2025-03-03"), KPI, COUNTS, anomalies=0)
    assert not any("Weekends" in s for s in short)  # rentang < 14 hari
    assert short[-1] == "No anomalous trips were detected for this selection."
    no_prev = ins.build_insights(F, KPI, COUNTS, {**KPI, "total_trips": 0})
    assert not any("Compared with" in s for s in no_prev)


# --- bagian yang memakai database -----------------------------------------------------------
@pytest.fixture(scope="module")
def quality_data(tmp_path_factory):
    """Data sintetis + koneksi DuckDB sendiri.

    Koneksi diganti lewat monkeypatch, jadi tes ini tidak bergantung pada pengaturan
    sumber data di utils.py (lokal / HuggingFace) dan tidak pernah menyentuh data asli.
    """
    rows = _make_rows()
    rows[10]["tpep_pickup_datetime"] = datetime(2024, 12, 31, 23, 0)
    rows[10]["tpep_dropoff_datetime"] = datetime(2024, 12, 31, 23, 30)
    rows[11]["passenger_count"] = None
    df = pl.DataFrame(rows)
    path = tmp_path_factory.mktemp("quality") / "yellow_tripdata_2025-01.parquet"
    df.write_parquet(path)

    con = duckdb.connect(":memory:")
    con.execute(f"CREATE VIEW trips AS SELECT * FROM read_parquet('{path.as_posix()}')")
    mp = pytest.MonkeyPatch()
    mp.setattr(q, "get_connection", lambda: con)
    # Versi queries.py tim menyimpan cache kolom is_anomaly; paksa dihitung ulang untuk tabel ini.
    mp.setattr(q, "_precomputed_anomaly", None, raising=False)
    yield df
    mp.undo()
    con.close()


def test_data_quality_report(quality_data):
    report = ins.data_quality_report()
    in_year = quality_data.filter(pl.col("tpep_pickup_datetime").dt.year() == 2025)
    assert report["total_rows"] == quality_data.height
    assert report["outside_year"] == 1
    assert report["missing_passenger"] == 1
    assert report["anomalies"] == flag_anomalies(in_year)["is_anomaly"].sum()
    assert sum(report["anomaly_by_rule"].values()) >= report["anomalies"]
    lines = ins.describe_quality(report)
    assert any("outside 2025" in s for s in lines)
    assert any("missing passenger count" in s for s in lines)
    assert any("most common issue" in s for s in lines)
    assert ins.describe_quality(report, "id")[0].startswith("Dataset berisi")


def test_describe_quality_clean_dataset():
    clean = {
        "total_rows": 1000, "outside_year": 0, "outside_pct": 0.0, "in_year_rows": 1000,
        "missing_passenger": 0, "missing_ratecode": 0, "anomalies": 0,
        "anomaly_pct": 0.0, "anomaly_by_rule": {},
    }
    lines = ins.describe_quality(clean)
    assert lines == [
        "The dataset has 1,000 records.",
        "All records have a pickup date within 2025.",
        "No anomalous trips were found within 2025.",
    ]


def test_previous_period_kpi_roundtrip(quality_data):
    jan = Filters("2025-01-01", "2025-01-31")
    kpi = q.kpi_summary(jan)
    assert kpi["total_trips"] > 0
    prev = q.kpi_summary(ins.previous_period(jan))  # Des 2024: hanya 1 baris di luar tahun
    assert prev["total_trips"] <= 1