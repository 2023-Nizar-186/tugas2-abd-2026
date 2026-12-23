"""Unduh data mentah NYC TLC Yellow Taxi 2025 secara idempoten.

Contoh:
    python scripts/unduh_data.py
    python scripts/unduh_data.py --months 1,2,3
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
import urllib.request
from pathlib import Path

import pyarrow.parquet as pq

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = PROJECT_ROOT / "data"
DEFAULT_URL = (
    "https://d37ci6vzurychx.cloudfront.net/trip-data/"
    "yellow_tripdata_2025-{month:02d}.parquet"
)


def parse_months(raw: str | None) -> list[int]:
    if raw is None or not raw.strip():
        return list(range(1, 13))
    months: set[int] = set()
    for part in raw.split(","):
        part = part.strip()
        if not part.isdigit() or not 1 <= int(part) <= 12:
            raise ValueError(f"Bulan tidak valid: {part!r}; gunakan angka 1 sampai 12")
        months.add(int(part))
    return sorted(months)


def _is_valid_parquet(path: Path) -> bool:
    try:
        return path.is_file() and path.stat().st_size > 0 and pq.ParquetFile(path).metadata.num_rows > 0
    except Exception:
        return False


def download_month(month: int, output_dir: Path, url_template: str) -> tuple[Path, bool]:
    destination = output_dir / f"yellow_tripdata_2025-{month:02d}.parquet"
    if _is_valid_parquet(destination):
        return destination, False

    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".part")
    temporary.unlink(missing_ok=True)
    url = url_template.format(month=month)
    request = urllib.request.Request(url, headers={"User-Agent": "abd-tugas2/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=300) as response, temporary.open("wb") as handle:
            shutil.copyfileobj(response, handle, length=1024 * 1024)
        if not _is_valid_parquet(temporary):
            raise RuntimeError("file unduhan bukan Parquet yang valid atau tidak memiliki baris")
        os.replace(temporary, destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return destination, True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Unduh data mentah NYC TLC Yellow Taxi 2025")
    parser.add_argument("--months", help="Bulan yang diunduh, contoh: 1,2,3 (default: semua)")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--url-template", default=os.environ.get("ABD_DATA_URL_TEMPLATE", DEFAULT_URL))
    args = parser.parse_args(argv)

    try:
        months = parse_months(args.months)
        downloaded = 0
        for month in months:
            path, changed = download_month(month, args.output_dir, args.url_template)
            state = "unduh" if changed else "lewati"
            print(f"[{state}] {path.name}")
            downloaded += int(changed)
        print(f"Selesai: {len(months)} file diperiksa, {downloaded} file baru diunduh.")
        return 0
    except Exception as exc:
        print(f"GAGAL mengunduh data: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

