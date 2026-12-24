"""Pipeline analitik lanjutan: prediksi total tarif perjalanan dengan evaluasi model.

Contoh:
    python scripts/train_model.py
    python scripts/train_model.py --sample-size 50000 --test-size 0.2 --seed 42
    python scripts/train_model.py --output data/model_metrics.json

Strategi hemat memori:
- Hanya kolom yang diperlukan yang dibaca dari Parquet (DuckDB column pruning).
- Sampel dibatasi (default 100.000 baris) memakai reservoir sampling DuckDB.
- Matriks fitur dikonversi ke float32 sebelum training; model tidak disimpan
  dan tidak dimuat saat startup dashboard — hanya ringkasan metrik JSON kecil.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import duckdb
import polars as pl
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.queries import _parquet_source

DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "model_metrics.json"
FEATURE_COLUMNS = [
    "trip_distance",
    "passenger_count",
    "RatecodeID",
    "PULocationID",
    "DOLocationID",
    "pickup_hour",
    "pickup_dow",
]
TARGET_COLUMN = "total_amount"
MAX_SAMPLE_SIZE = 500_000


def _positive_int(value: int, name: str, maximum: int) -> int:
    number = int(value)
    if number < 1:
        raise ValueError(f"{name} harus >= 1")
    return min(number, maximum)


def _test_size(value: float) -> float:
    fraction = float(value)
    if not 0 < fraction < 1:
        raise ValueError("test_size harus di antara 0 dan 1")
    return fraction


def _valid_condition(columns: set[str]) -> str:
    if "is_anomaly" in columns:
        return "NOT COALESCE(is_anomaly, FALSE)"
    duration_min = "date_diff('second', tpep_pickup_datetime, tpep_dropoff_datetime) / 60.0"
    return (
        "total_amount >= 0 "
        "AND NOT (trip_distance = 0 AND total_amount > 0) "
        f"AND {duration_min} >= 0 AND {duration_min} <= 1440 "
        "AND trip_distance <= 100 AND total_amount <= 500"
    )


def load_sample(sample_size: int = 100_000, seed: int = 42) -> pl.DataFrame:
    """Ambil sampel terbatas dari dataset terproses (HF default atau lokal)."""
    size = _positive_int(sample_size, "sample_size", MAX_SAMPLE_SIZE)
    seed = int(seed)

    con = duckdb.connect(":memory:")
    try:
        con.execute("SET enable_http_metadata_cache = true")
        con.execute("SET parquet_metadata_cache = true")
        source = _parquet_source()
        con.execute(
            f"CREATE VIEW trips AS SELECT * FROM read_parquet({source}, union_by_name = true)"
        )
        columns = {row[1] for row in con.execute("DESCRIBE trips").fetchall()}
        valid_condition = _valid_condition(columns)
        query = f"""
            SELECT trip_distance,
                   COALESCE(passenger_count, 0) AS passenger_count,
                   COALESCE(RatecodeID, 0) AS RatecodeID,
                   PULocationID,
                   DOLocationID,
                   hour(tpep_pickup_datetime) AS pickup_hour,
                   isodow(tpep_pickup_datetime) AS pickup_dow,
                   total_amount
            FROM trips
            WHERE tpep_pickup_datetime >= TIMESTAMP '2025-01-01 00:00:00'
              AND tpep_pickup_datetime < TIMESTAMP '2026-01-01 00:00:00'
              AND {valid_condition}
              AND total_amount IS NOT NULL
              AND trip_distance IS NOT NULL
              AND PULocationID IS NOT NULL
              AND DOLocationID IS NOT NULL
            USING SAMPLE reservoir({size} ROWS) REPEATABLE ({seed})
        """
        return con.sql(query).pl()
    finally:
        con.close()


def train_and_evaluate(
    frame: pl.DataFrame,
    test_size: float = 0.2,
    seed: int = 42,
) -> dict:
    """Latih model regresi pada sampel kecil dan kembalikan ringkasan metrik."""
    fraction = _test_size(test_size)
    seed = int(seed)

    required = [*FEATURE_COLUMNS, TARGET_COLUMN]
    missing = [column for column in required if column not in frame.columns]
    if missing:
        raise ValueError(f"Kolom wajib untuk model hilang: {missing}")
    data = frame.select(required).drop_nulls()
    if data.height < 10:
        raise ValueError("Sampel data terlalu sedikit untuk melatih model (minimal 10 baris)")

    features = data.select(FEATURE_COLUMNS).to_numpy().astype("float32")
    target = data[TARGET_COLUMN].to_numpy().astype("float32")
    x_train, x_test, y_train, y_test = train_test_split(
        features, target, test_size=fraction, random_state=seed
    )
    model = HistGradientBoostingRegressor(
        max_iter=100,
        learning_rate=0.1,
        max_depth=6,
        random_state=seed,
    )
    model.fit(x_train, y_train)
    prediction = model.predict(x_test)
    rmse = float(mean_squared_error(y_test, prediction) ** 0.5)
    mae = float(mean_absolute_error(y_test, prediction))
    r2 = float(r2_score(y_test, prediction))
    return {
        "target": TARGET_COLUMN,
        "model": "HistGradientBoostingRegressor",
        "features": FEATURE_COLUMNS,
        "sample_rows": data.height,
        "train_rows": len(y_train),
        "test_rows": len(y_test),
        "test_size": fraction,
        "random_state": seed,
        "metrics": {
            "rmse": round(rmse, 4),
            "mae": round(mae, 4),
            "r2": round(r2, 4),
        },
        "memory_strategy": (
            "DuckDB projection + reservoir sample terbatas, float32, "
            "tanpa menyimpan model/Parquet di memori dashboard"
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Latih model prediksi total_amount dan simpan metrik evaluasi."
    )
    parser.add_argument("--sample-size", type=int, default=100_000)
    parser.add_argument("--test-size", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)

    try:
        _positive_int(args.sample_size, "sample_size", MAX_SAMPLE_SIZE)
        _test_size(args.test_size)
        sample = load_sample(args.sample_size, args.seed)
        if sample.is_empty():
            raise RuntimeError("Sampel kosong; periksa sumber data dan filter 2025.")
        result = train_and_evaluate(sample, args.test_size, args.seed)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    except Exception as exc:
        print(f"GAGAL: {exc}", file=sys.stderr)
        return 1

    metrics = result["metrics"]
    print(
        f"Model {result['model']} untuk {result['target']} "
        f"({result['sample_rows']:,} sampel; train={result['train_rows']:,}, "
        f"test={result['test_rows']:,})"
    )
    print(
        f"RMSE={metrics['rmse']:.4f} | MAE={metrics['mae']:.4f} | R2={metrics['r2']:.4f}"
    )
    print(f"Metrik disimpan ke {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
