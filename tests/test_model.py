"""Test pipeline analitik lanjutan dengan data sintetis (tanpa jaringan)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import polars as pl
import pytest

_spec = importlib.util.spec_from_file_location(
    "train_model", Path(__file__).resolve().parent.parent / "scripts" / "train_model.py"
)
tm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tm)


def _synthetic(n: int = 300) -> pl.DataFrame:
    distance = [1.0 + (i % 15) * 0.5 for i in range(n)]
    return pl.DataFrame(
        {
            "trip_distance": distance,
            "passenger_count": [1 + i % 4 for i in range(n)],
            "RatecodeID": [1 if i % 5 else 2 for i in range(n)],
            "PULocationID": [132 if i % 2 else 161 for i in range(n)],
            "DOLocationID": [230 if i % 2 else 237 for i in range(n)],
            "pickup_hour": [i % 24 for i in range(n)],
            "pickup_dow": [1 + i % 7 for i in range(n)],
            "total_amount": [4.0 + 3.0 * d + (i % 3) * 0.1 for i, d in enumerate(distance)],
        }
    )


def test_train_and_evaluate_returns_expected_metrics():
    result = tm.train_and_evaluate(_synthetic(), test_size=0.2, seed=42)
    assert result["model"] == "HistGradientBoostingRegressor"
    assert result["target"] == "total_amount"
    assert result["sample_rows"] == 300
    assert result["train_rows"] == 240
    assert result["test_rows"] == 60
    metrics = result["metrics"]
    assert set(metrics) == {"rmse", "mae", "r2"}
    assert metrics["rmse"] >= 0
    assert metrics["mae"] >= 0
    assert metrics["r2"] > 0.8


def test_train_and_evaluate_validates_input():
    with pytest.raises(ValueError):
        tm.train_and_evaluate(_synthetic(), test_size=1.0)
    with pytest.raises(ValueError):
        tm.train_and_evaluate(_synthetic().drop("trip_distance"))
    with pytest.raises(ValueError):
        tm.train_and_evaluate(_synthetic().head(5))


def test_main_writes_metrics_json(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(tm, "load_sample", lambda *_: _synthetic())
    output = tmp_path / "model_metrics.json"
    assert tm.main(["--output", str(output), "--sample-size", "100"]) == 0
    saved = json.loads(output.read_text(encoding="utf-8"))
    assert saved["metrics"]["rmse"] >= 0
    assert "Metrik disimpan ke" in capsys.readouterr().out
