"""Tes pemilihan sumber data: Hugging Face default dan fallback lokal."""

from datetime import datetime

from src import queries as q
from src import utils


def _clear_source_env(monkeypatch):
    monkeypatch.delenv("ABD_HF_DATASET", raising=False)
    monkeypatch.delenv("ABD_DATA_DIR", raising=False)
    monkeypatch.delenv("ABD_USE_LOCAL", raising=False)


def test_default_hf_pattern(monkeypatch):
    _clear_source_env(monkeypatch)
    assert utils.hf_pattern() == "hf://datasets/Nizar-186/nyc-taxi-processed-2025/*.parquet"
    assert utils.use_local_data() is False
    assert q._parquet_source() == "'hf://datasets/Nizar-186/nyc-taxi-processed-2025/*.parquet'"


def test_hf_dataset_override(monkeypatch):
    _clear_source_env(monkeypatch)
    monkeypatch.setenv("ABD_HF_DATASET", "user/dataset")
    assert utils.hf_pattern() == "hf://datasets/user/dataset/*.parquet"
    assert q._parquet_source() == "'hf://datasets/user/dataset/*.parquet'"


def test_hf_pattern_escapes_quote(monkeypatch):
    _clear_source_env(monkeypatch)
    monkeypatch.setenv("ABD_HF_DATASET", "user/data'set")
    assert q._parquet_source() == "'hf://datasets/user/data''set/*.parquet'"


def test_local_mode_via_data_dir(monkeypatch):
    _clear_source_env(monkeypatch)
    monkeypatch.setenv("ABD_DATA_DIR", "C:/tmp/data")
    assert utils.use_local_data() is True


def test_local_mode_via_flag(monkeypatch):
    _clear_source_env(monkeypatch)
    monkeypatch.setenv("ABD_USE_LOCAL", "1")
    assert utils.use_local_data() is True


def test_local_parquet_source(monkeypatch, tmp_path):
    _clear_source_env(monkeypatch)
    monkeypatch.setenv("ABD_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(q, "ensure_data", lambda: [tmp_path / "a.parquet"])
    expected_path = (tmp_path / "a.parquet").resolve().as_posix()
    assert q._parquet_source() == f"['{expected_path}']"


def test_build_where_params_uses_bound_parameters():
    filters = utils.Filters(
        "2025-01-01",
        "2025-01-31",
        pickup_zones=(1, 2),
        payment_types=(1,),
    )
    sql, params = utils.build_where_params(filters)
    assert sql.count("?") == 5
    assert "TIMESTAMP '" not in sql
    assert "PULocationID IN (?,?)" in sql
    assert "payment_type IN (?)" in sql
    assert params[:2] == [datetime(2025, 1, 1), datetime(2025, 2, 1)]
    assert params[2:] == [1, 2, 1]
