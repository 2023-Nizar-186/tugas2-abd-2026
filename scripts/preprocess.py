"""Bangun Parquet terproses (fitur turunan + flag anomali) dari data mentah NYC TLC.

Jalankan dari root repo:
    python scripts/preprocess.py
    python scripts/preprocess.py --months 1,2
    python scripts/preprocess.py --force
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

import polars as pl
import pyarrow.parquet as pq

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.transform import add_trip_columns, flag_anomalies  # noqa: E402
from src.utils import FILE_PATTERN  # noqa: E402

DEFAULT_INPUT = PROJECT_ROOT / "data"
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "processed"

FEATURE_COLUMNS = [
    "trip_duration_min",
    "pickup_hour",
    "pickup_dow",
    "pickup_month",
    "avg_speed_mph",
    "payment_label",
    "rate_code_label",
    "anomaly_reason",
    "is_anomaly",
]

REQUIRED_COLUMNS = {
    "tpep_pickup_datetime",
    "tpep_dropoff_datetime",
    "passenger_count",
    "trip_distance",
    "RatecodeID",
    "PULocationID",
    "DOLocationID",
    "payment_type",
    "fare_amount",
    "tip_amount",
    "total_amount",
}


def parse_months(raw: str | None) -> list[int] | None:
    if raw is None or not raw.strip():
        return None
    months: set[int] = set()
    for part in raw.split(","):
        part = part.strip()
        if not part.isdigit() or not 1 <= int(part) <= 12:
            raise SystemExit(f"Bulan tidak valid: {part!r} (pakai 1..12, contoh: 1,2,3)")
        months.add(int(part))
    return sorted(months)


def find_inputs(input_dir: Path, months: list[int] | None) -> list[Path]:
    files = sorted(input_dir.glob(FILE_PATTERN))
    if months:
        wanted = {f"yellow_tripdata_2025-{m:02d}.parquet" for m in months}
        files = [p for p in files if p.name in wanted]
    return files


def process_file(src: Path, dst: Path, force: bool) -> tuple[int, int, bool] | None:
    if (
        not force
        and dst.exists()
        and dst.stat().st_mtime >= src.stat().st_mtime
        and dst.stat().st_size > 0
    ):
        return None

    parquet = pq.ParquetFile(src)
    input_columns = set(parquet.schema.names)
    missing = sorted(REQUIRED_COLUMNS - input_columns)
    if missing:
        raise RuntimeError(f"{src.name}: kolom wajib hilang: {missing}")
    in_rows = parquet.metadata.num_rows
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".part")
    tmp.unlink(missing_ok=True)

    lf = pl.scan_parquet(src)
    prepared = flag_anomalies(add_trip_columns(lf))
    try:
        prepared.sink_parquet(tmp, compression="zstd", statistics=True)
        meta = pq.ParquetFile(tmp).metadata
        if meta.num_rows != in_rows:
            raise RuntimeError(
                f"Jumlah baris hasil ({meta.num_rows:,}) != input ({in_rows:,})"
            )
        missing = [c for c in FEATURE_COLUMNS if c not in meta.schema.names]
        if missing:
            raise RuntimeError(f"Kolom fitur tidak lengkap: {missing}")
        os.replace(tmp, dst)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise

    stats = (
        pl.scan_parquet(dst)
        .select(pl.col("is_anomaly").sum().alias("anomalies"))
        .collect()
    )
    anomalies = int(stats["anomalies"][0] or 0)
    return in_rows, anomalies, True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Preprocessing Parquet NYC TLC 2025 (fitur turunan + flag anomali)."
    )
    parser.add_argument("--months", help="Bulan yang diproses, contoh: 1,2,3 (default: semua)")
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--force", action="store_true", help="Timpa output yang sudah ada")
    args = parser.parse_args(argv)

    months = parse_months(args.months)
    inputs = find_inputs(args.input_dir, months)
    if not inputs:
        print(
            f"Tidak ada file cocok '{FILE_PATTERN}' di {args.input_dir}",
            file=sys.stderr,
        )
        return 1

    t0 = time.perf_counter()
    total_rows = 0
    total_anomalies = 0
    processed = 0

    print(f"Input  : {args.input_dir}")
    print(f"Output : {args.output_dir}")
    print(f"File   : {len(inputs)} parquet\n")

    for i, src in enumerate(inputs, start=1):
        dst = args.output_dir / src.name
        start = time.perf_counter()
        result = process_file(src, dst, args.force)
        elapsed = time.perf_counter() - start
        if result is None:
            print(f"[{i}/{len(inputs)}] Lewati (sudah ada): {dst.name}")
            continue
        rows, anomalies, _ = result
        total_rows += rows
        total_anomalies += anomalies
        processed += 1
        pct = anomalies / rows * 100 if rows else 0.0
        print(
            f"[{i}/{len(inputs)}] {dst.name}: {rows:,} baris, "
            f"{anomalies:,} anomali ({pct:.2f}%), {elapsed:.1f} dtk"
        )

    elapsed = time.perf_counter() - t0
    print(
        f"\nSelesai: {processed}/{len(inputs)} file diproses dalam {elapsed:.1f} dtk. "
        f"Total {total_rows:,} baris, {total_anomalies:,} anomali."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
