"""Tes pipeline pembuat dataset olahan (data sintetis, tanpa unduh)."""

import importlib.util
from pathlib import Path

import polars as pl
import pytest

from src.transform import flag_anomalies
from tests.test_queries import _make_rows

_spec = importlib.util.spec_from_file_location(
    "build_dataset", Path(__file__).resolve().parent.parent / "scripts" / "build_dataset.py"
)
bd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bd)


@pytest.fixture()
def raw_dir(tmp_path):
    df = pl.DataFrame(_make_rows())
    folder = tmp_path / "raw"
    folder.mkdir()
    for month in (1, 2):
        part = df.filter(pl.col("tpep_pickup_datetime").dt.month() == month)
        part.write_parquet(folder / f"yellow_tripdata_2025-{month:02d}.parquet")
    return folder, df


def _run(raw, out):
    return bd.main(["--input-dir", str(raw), "--out", str(out)])


def test_build_adds_consistent_anomaly_flag(raw_dir, tmp_path, capsys):
    raw, df = raw_dir
    out = tmp_path / "out"
    assert _run(raw, out) == 0
    processed = pl.read_parquet(str(out / "yellow_tripdata_2025-*.parquet"))
    assert processed.height == df.height
    assert processed["is_anomaly"].null_count() == 0
    assert processed["is_anomaly"].sum() == flag_anomalies(df)["is_anomaly"].sum()
    assert "Selesai: 2 file" in capsys.readouterr().out


def test_build_is_idempotent_and_leaves_no_temp_files(raw_dir, tmp_path):
    raw, _ = raw_dir
    out = tmp_path / "out"
    assert _run(raw, out) == 0
    first = pl.read_parquet(str(out / "*.parquet")).sort("tpep_pickup_datetime", "total_amount")
    assert _run(raw, out) == 0
    second = pl.read_parquet(str(out / "*.parquet")).sort("tpep_pickup_datetime", "total_amount")
    assert first.equals(second)
    assert len(list(out.glob("*.parquet"))) == 2
    assert not list(out.glob("*.part"))


def test_rebuild_from_processed_does_not_duplicate_flag(raw_dir, tmp_path):
    raw, _ = raw_dir
    once, twice = tmp_path / "once", tmp_path / "twice"
    assert _run(raw, once) == 0
    assert bd.main(["--input-dir", str(once), "--out", str(twice)]) == 0
    cols = pl.read_parquet(str(twice / "yellow_tripdata_2025-01.parquet")).columns
    assert cols.count("is_anomaly") == 1


def test_missing_required_column_exits_2(tmp_path, capsys):
    raw = tmp_path / "raw"
    raw.mkdir()
    pl.DataFrame(_make_rows()).drop("total_amount").write_parquet(
        raw / "yellow_tripdata_2025-01.parquet"
    )
    out = tmp_path / "out"
    assert _run(raw, out) == 2
    assert "total_amount" in capsys.readouterr().err
    assert not list(out.glob("*.parquet"))


def test_no_input_files_exits_1(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    assert _run(empty, tmp_path / "out") == 1
