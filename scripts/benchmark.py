"""Ukur waktu eksekusi tiap kueri (cold vs warm) dan efek cache Streamlit.

Jalankan dari root repo:  python scripts/benchmark.py
Hasilnya berupa tabel Markdown, salin ke README.md / docs/architecture.md.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import queries as q
from src.utils import Filters

FULL = Filters("2025-01-01", "2025-12-31")
ONE_MONTH = Filters("2025-01-01", "2025-01-31")
FILTERED = FULL._replace(pickup_zones=(132, 138), payment_types=(1,))

CASES = [
    ("kpi_summary", lambda f: q.kpi_summary(f)),
    ("daily_trend (window fn)", lambda f: q.daily_trend(f)),
    ("dow_hour_counts", lambda f: q.dow_hour_counts(f)),
    ("fare_histogram", lambda f: q.fare_histogram(f)),
    ("distribution_stats", lambda f: q.distribution_stats(f)),
    ("anomaly_summary", lambda f: q.anomaly_summary(f)),
    ("top_zones (pickup)", lambda f: q.top_zones(f, "pickup")),
    ("top_routes", lambda f: q.top_routes(f)),
    ("trip_details (500 baris)", lambda f: q.trip_details(f)),
]


def timed(fn, *args) -> float:
    start = time.perf_counter()
    fn(*args)
    return time.perf_counter() - start


def main() -> None:
    t0 = time.perf_counter()
    q.get_connection()
    print(f"Koneksi + view siap: {time.perf_counter() - t0:.2f} dtk")
    info = q.dataset_overview()
    print(f"Total baris: {info['total_rows']:,}\n")

    print("| Kueri | Filter | Cold (dtk) | Warm rata-rata (dtk) |")
    print("|---|---|---:|---:|")
    for name, fn in CASES:
        for label, f in (("Setahun", FULL), ("1 bulan", ONE_MONTH), ("Zona+payment", FILTERED)):
            cold = timed(fn, f)
            warm = sum(timed(fn, f) for _ in range(2)) / 2
            print(f"| {name} | {label} | {cold:.2f} | {warm:.2f} |")

    try:
        from src import service
    except ImportError as exc:  # streamlit belum terpasang
        print(f"\n(Lewati uji cache Streamlit: {exc})")
        return
    print("\n| Panggilan | Waktu (dtk) |")
    print("|---|---:|")
    print(f"| service.daily_trend, cache MISS | {timed(service.daily_trend, FULL):.3f} |")
    print(f"| service.daily_trend, cache HIT  | {timed(service.daily_trend, FULL):.4f} |")


if __name__ == "__main__":
    main()