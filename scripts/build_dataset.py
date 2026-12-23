from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.queries import ANY_ANOMALY
from src.utils import FILE_PATTERN, PROJECT_ROOT, ensure_data

REQUIRED_COLUMNS = (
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
)


class SchemaError(Exception):
    """Kolom wajib tidak ada pada file masukan."""


def _q(path: Path) -> str:
    return path.resolve().as_posix().replace("'", "''")


def build_file(src: Path, dest_dir: Path, con: duckdb.DuckDBPyConnection) -> dict:  
    columns = {
        row[0].lower()
        for row in con.execute(f"DESCRIBE SELECT * FROM read_parquet('{_q(src)}')").fetchall()
    }
    missing = [c for c in REQUIRED_COLUMNS if c.lower() not in columns]
    if missing:
        raise SchemaError(f"{src.name}: kolom wajib hilang: {missing}")

    exclude = " EXCLUDE (is_anomaly)" if "is_anomaly" in columns else ""
    dest = dest_dir / src.name
    tmp = dest.with_name(dest.name + ".part")
    try:
        con.execute(
            f"""COPY (
                    SELECT *{exclude}, COALESCE(({ANY_ANOMALY}), FALSE) AS is_anomaly
                    FROM read_parquet('{_q(src)}')
                ) TO '{_q(tmp)}' (FORMAT parquet, COMPRESSION zstd)"""
        )
        rows_in = con.execute(f"SELECT COUNT(*) FROM read_parquet('{_q(src)}')").fetchone()[0]
        rows_out, anomalies = con.execute(
            f"SELECT COUNT(*), COUNT(*) FILTER (WHERE is_anomaly) FROM read_parquet('{_q(tmp)}')"
        ).fetchone()
        if rows_in != rows_out:
            raise RuntimeError(f"{src.name}: baris masukan {rows_in} != keluaran {rows_out}")
        os.replace(tmp, dest)
    finally:
        tmp.unlink(missing_ok=True)
    return {"file": dest.name, "rows": rows_out, "anomalies": anomalies}


def build(files: list[Path], dest_dir: Path) -> list[dict]:
    dest_dir.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(":memory:")
    try:
        return [build_file(Path(f), dest_dir, con) for f in files]
    finally:
        con.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Bangun dataset olahan dari data mentah NYC TLC."
    )
    parser.add_argument("--input-dir", help="Folder berisi file mentah (default: unduh ke folder data)")
    parser.add_argument("--out", default=str(PROJECT_ROOT / "data" / "processed"))
    args = parser.parse_args(argv)

    try:
        if args.input_dir:
            files = sorted(Path(args.input_dir).glob(FILE_PATTERN))
        else:
            files = ensure_data()
        if not files:
            print(f"GAGAL: tidak ada file {FILE_PATTERN} untuk diolah.", file=sys.stderr)
            return 1
        stats = build(files, Path(args.out))
    except SchemaError as exc:
        print(f"GAGAL (skema): {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  
        print(f"GAGAL: {exc}", file=sys.stderr)
        return 1

    print("| File | Baris | Anomali |\n|---|---:|---:|")
    for s in stats:
        print(f"| {s['file']} | {s['rows']:,} | {s['anomalies']:,} |")
    total, bad = sum(s["rows"] for s in stats), sum(s["anomalies"] for s in stats)
    print(f"\nSelesai: {len(stats)} file, {total:,} baris, {bad:,} anomali -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
