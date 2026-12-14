"""Kueri DuckDB untuk NYC Mobility Analytics Dashboard.

Semua fungsi menerima `Filters` (src/utils.py) dan mengembalikan hasil AGREGASI kecil
(pl.DataFrame atau dict), bukan data mentah. DuckDB membaca file Parquet langsung,
Polars dipakai untuk transformasi lanjutan (src/transform.py).

Keamanan SQL: nilai dari pengguna hanya masuk lewat `build_where` (divalidasi sebagai
date/int) atau whitelist di bawah. Jangan menyisipkan string bebas ke SQL.
"""

from __future__ import annotations

import threading

import duckdb
import polars as pl

from src.transform import (
    LBL_FAR,
    LBL_HIGH_FARE,
    LBL_LONG_DUR,
    LBL_NEG_DUR,
    LBL_NEG_FARE,
    LBL_ZERO_DIST,
    MAX_DISTANCE_MILES,
    MAX_DURATION_MIN,
    MAX_FARE_USD,
    add_trip_columns,
    flag_anomalies,
    moving_average,
)
from src.utils import Filters, build_where, ensure_data, glob_pattern, zone_label

# ----------------------------------------------------------------------------
# Koneksi
# ----------------------------------------------------------------------------
_lock = threading.Lock()
_con: duckdb.DuckDBPyConnection | None = None


def get_connection() -> duckdb.DuckDBPyConnection:
    """Satu koneksi in-memory per proses; view `trips` menunjuk ke semua Parquet 2025."""
    global _con
    with _lock:
        if _con is None:
            ensure_data()
            con = duckdb.connect(":memory:")
            # union_by_name: aman jika skema antarbulan sedikit berbeda
            # (mis. Airport_fee vs airport_fee, atau tipe kolom int vs double).
            con.execute(
                f"CREATE VIEW trips AS SELECT * FROM "
                f"read_parquet('{glob_pattern()}', union_by_name = true)"
            )
            _con = con
        return _con


def reset_connection() -> None:
    """Tutup koneksi (dipakai tes agar bisa mengganti folder data)."""
    global _con
    with _lock:
        if _con is not None:
            _con.close()
        _con = None


def _run(sql: str) -> pl.DataFrame:
    # cursor() = koneksi turunan yang aman dipakai dari thread Streamlit yang berbeda.
    cur = get_connection().cursor()
    try:
        # con.sql(...).pl() jalan di DuckDB lama maupun 2.x (execute(...).pl() tidak di 2.x).
        return cur.sql(sql).pl()
    finally:
        cur.close()


# ----------------------------------------------------------------------------
# Whitelist & fragmen SQL
# ----------------------------------------------------------------------------
GRAINS = ("hour", "day", "week", "month")
ZONE_COLUMNS = {"pickup": "PULocationID", "dropoff": "DOLocationID"}
METRIC_COLUMNS = ("total_amount", "trip_distance", "fare_amount", "tip_amount")
DETAIL_ORDER_COLUMNS = (
    "tpep_pickup_datetime",
    "trip_distance",
    "fare_amount",
    "total_amount",
)

DURATION_MIN = "date_diff('second', tpep_pickup_datetime, tpep_dropoff_datetime) / 60.0"

# Aturan yang SAMA dengan transform.flag_anomalies (label & ambang diimpor dari sana).
ANOMALY_RULES = {
    LBL_NEG_FARE: "total_amount < 0",
    LBL_ZERO_DIST: "(trip_distance = 0 AND total_amount > 0)",
    LBL_NEG_DUR: f"{DURATION_MIN} < 0",
    LBL_LONG_DUR: f"{DURATION_MIN} > {MAX_DURATION_MIN}",
    LBL_FAR: f"trip_distance > {MAX_DISTANCE_MILES}",
    LBL_HIGH_FARE: f"total_amount > {MAX_FARE_USD}",
}
ANY_ANOMALY = " OR ".join(f"({cond})" for cond in ANOMALY_RULES.values())
VALID_TRIP = f"NOT COALESCE({ANY_ANOMALY}, FALSE)"


def _where(f: Filters, valid_only: bool = True) -> str:
    """Klausa WHERE dari filter dashboard; opsional membuang perjalanan anomali."""
    base = build_where(f)
    return f"{base} AND {VALID_TRIP}" if valid_only else base


def _check(value, allowed, name: str) -> None:
    if value not in allowed:
        raise ValueError(f"{name} harus salah satu dari {list(allowed)}, bukan {value!r}")


def _with_zone_label(df: pl.DataFrame, col: str, out: str) -> pl.DataFrame:
    labels = [zone_label(int(z)) for z in df[col].to_list()]
    return df.with_columns(pl.Series(out, labels, dtype=pl.String))


# ----------------------------------------------------------------------------
# Ringkasan & opsi filter
# ----------------------------------------------------------------------------
def dataset_overview() -> dict:
    """Jumlah baris total dan rentang waktu penjemputan (tanpa filter)."""
    row = _run(
        """SELECT COUNT(*) AS total_rows,
                  MIN(tpep_pickup_datetime) AS min_pickup,
                  MAX(tpep_pickup_datetime) AS max_pickup
           FROM trips"""
    ).row(0, named=True)
    return row


def filter_options() -> dict:
    """Nilai payment_type dan RatecodeID yang benar-benar ada di data (untuk sidebar)."""
    out = {}
    for key, col in (("payment_types", "payment_type"), ("rate_codes", "RatecodeID")):
        df = _run(
            f"SELECT DISTINCT CAST({col} AS INTEGER) AS v FROM trips "
            f"WHERE {col} IS NOT NULL ORDER BY 1"
        )
        out[key] = df["v"].to_list()
    return out


def kpi_summary(f: Filters, valid_only: bool = True) -> dict:
    """Empat KPI: total trip, rata-rata tarif, rata-rata jarak, total pendapatan."""
    row = _run(
        f"""SELECT COUNT(*) AS total_trips,
                   AVG(total_amount) AS avg_fare,
                   AVG(trip_distance) AS avg_distance,
                   SUM(total_amount) AS total_revenue
            FROM trips WHERE {_where(f, valid_only)}"""
    ).row(0, named=True)
    return {k: (v if v is not None else 0) for k, v in row.items()}


# ----------------------------------------------------------------------------
# Tab 1: analisis temporal
# ----------------------------------------------------------------------------
def trips_by_period(f: Filters, grain: str = "day", valid_only: bool = True) -> pl.DataFrame:
    """Jumlah trip, rata-rata tarif/jarak, pendapatan per jam/hari/minggu/bulan."""
    _check(grain, GRAINS, "grain")
    return _run(
        f"""SELECT date_trunc('{grain}', tpep_pickup_datetime) AS period,
                   COUNT(*) AS trips,
                   AVG(total_amount) AS avg_fare,
                   AVG(trip_distance) AS avg_distance,
                   SUM(total_amount) AS revenue
            FROM trips WHERE {_where(f, valid_only)}
            GROUP BY 1 ORDER BY 1"""
    )


def daily_trend(f: Filters, window: int = 7, valid_only: bool = True) -> pl.DataFrame:
    """Tren harian dengan WINDOW FUNCTION DuckDB (kumulatif + MA trips) dan MA tarif via Polars.

    Catatan: MA berbasis baris, jadi hari tanpa data (karena filter) tidak dihitung sebagai 0.
    """
    window = int(window)
    if window < 1:
        raise ValueError("window harus >= 1")
    df = _run(
        f"""WITH daily AS (
                SELECT CAST(tpep_pickup_datetime AS DATE) AS day,
                       COUNT(*) AS trips,
                       AVG(total_amount) AS avg_fare,
                       SUM(total_amount) AS revenue
                FROM trips WHERE {_where(f, valid_only)}
                GROUP BY 1
            )
            SELECT day, trips, avg_fare, revenue,
                   CAST(SUM(trips) OVER (ORDER BY day) AS BIGINT) AS cum_trips,
                   AVG(trips) OVER (
                       ORDER BY day ROWS BETWEEN {window - 1} PRECEDING AND CURRENT ROW
                   ) AS trips_ma
            FROM daily ORDER BY day"""
    )
    return moving_average(df, "avg_fare", window, "avg_fare_ma")


def hourly_pattern(f: Filters, valid_only: bool = True) -> pl.DataFrame:
    """Aktivitas per jam (0-23)."""
    return _run(
        f"""SELECT hour(tpep_pickup_datetime) AS pickup_hour,
                   COUNT(*) AS trips,
                   AVG(total_amount) AS avg_fare,
                   AVG(trip_distance) AS avg_distance
            FROM trips WHERE {_where(f, valid_only)}
            GROUP BY 1 ORDER BY 1"""
    )


def dow_hour_counts(f: Filters, valid_only: bool = True) -> pl.DataFrame:
    """Jumlah trip per (hari 1=Senin..7=Minggu, jam). Masukan untuk transform.pivot_heatmap
    dan transform.find_peak."""
    return _run(
        f"""SELECT isodow(tpep_pickup_datetime) AS pickup_dow,
                   hour(tpep_pickup_datetime) AS pickup_hour,
                   COUNT(*) AS trips
            FROM trips WHERE {_where(f, valid_only)}
            GROUP BY 1, 2 ORDER BY 1, 2"""
    )


# ----------------------------------------------------------------------------
# Tab 2: tarif & distribusi
# ----------------------------------------------------------------------------
def fare_histogram(
    f: Filters, bin_width: float = 5, max_fare: float = 100, valid_only: bool = True
) -> pl.DataFrame:
    """Histogram total_amount dihitung di DuckDB (hanya jumlah per bin yang dikirim ke UI)."""
    bw, mx = float(bin_width), float(max_fare)
    if bw <= 0 or mx <= 0:
        raise ValueError("bin_width dan max_fare harus > 0")
    df = _run(
        f"""SELECT CAST(floor(total_amount / {bw}) * {bw} AS DOUBLE) AS bin_start,
                   COUNT(*) AS trips
            FROM trips
            WHERE {_where(f, valid_only)} AND total_amount >= 0 AND total_amount < {mx}
            GROUP BY 1 ORDER BY 1"""
    )
    return df.with_columns((pl.col("bin_start") + bw).alias("bin_end"))


def distribution_stats(f: Filters, column: str = "total_amount", valid_only: bool = False) -> pl.DataFrame:
    """Statistik untuk box plot: min, kuartil, p95, max, mean, std + pagar Tukey (IQR).

    Default valid_only=False supaya outlier tetap terlihat. Kuantil memakai
    approx_quantile (cepat untuk puluhan juta baris, selisih kecil dari nilai eksak).
    """
    _check(column, METRIC_COLUMNS, "column")
    df = _run(
        f"""SELECT COUNT({column}) AS n,
                   MIN({column}) AS min,
                   approx_quantile({column}, 0.25) AS q1,
                   approx_quantile({column}, 0.50) AS median,
                   approx_quantile({column}, 0.75) AS q3,
                   approx_quantile({column}, 0.95) AS p95,
                   MAX({column}) AS max,
                   AVG({column}) AS mean,
                   STDDEV_SAMP({column}) AS std
            FROM trips WHERE {_where(f, valid_only)}"""
    )
    return df.with_columns(
        (pl.col("q3") - pl.col("q1")).alias("iqr"),
    ).with_columns(
        pl.max_horizontal(pl.col("min"), pl.col("q1") - 1.5 * pl.col("iqr")).alias("lower_fence"),
        pl.min_horizontal(pl.col("max"), pl.col("q3") + 1.5 * pl.col("iqr")).alias("upper_fence"),
    )


def anomaly_summary(f: Filters) -> pl.DataFrame:
    """Jumlah perjalanan per jenis anomali dalam filter aktif (satu kali scan data)."""
    cols = ", ".join(
        f'COUNT(*) FILTER (WHERE {cond}) AS "{label}"' for label, cond in ANOMALY_RULES.items()
    )
    wide = _run(f"SELECT {cols} FROM trips WHERE {build_where(f)}")
    return wide.unpivot(variable_name="reason", value_name="trips").sort("trips", descending=True)


def anomaly_samples(f: Filters, limit: int = 200) -> pl.DataFrame:
    """Contoh perjalanan anomali (disaring di DuckDB, diberi alasan lewat Polars flag_anomalies)."""
    limit = min(int(limit), 10_000)
    df = _run(
        f"""SELECT tpep_pickup_datetime, tpep_dropoff_datetime, PULocationID, DOLocationID,
                   trip_distance, fare_amount, total_amount, payment_type, RatecodeID
            FROM trips
            WHERE {build_where(f)} AND ({ANY_ANOMALY})
            ORDER BY abs(total_amount) DESC NULLS LAST
            LIMIT {limit}"""
    )
    return flag_anomalies(df)


# ----------------------------------------------------------------------------
# Tab 3: spasial
# ----------------------------------------------------------------------------
def top_zones(
    f: Filters, kind: str = "pickup", n: int | None = 15, valid_only: bool = True
) -> pl.DataFrame:
    """Zona dengan trip terbanyak. n=None -> semua zona (untuk peta/choropleth)."""
    _check(kind, ZONE_COLUMNS, "kind")
    col = ZONE_COLUMNS[kind]
    limit = f"LIMIT {int(n)}" if n else ""
    df = _run(
        f"""SELECT {col} AS zone_id,
                   COUNT(*) AS trips,
                   AVG(total_amount) AS avg_fare,
                   AVG(trip_distance) AS avg_distance,
                   SUM(total_amount) AS revenue
            FROM trips WHERE {_where(f, valid_only)} AND {col} IS NOT NULL
            GROUP BY 1 ORDER BY trips DESC {limit}"""
    )
    return _with_zone_label(df, "zone_id", "zone")


def top_routes(f: Filters, n: int = 15, valid_only: bool = True) -> pl.DataFrame:
    """Pasangan zona asal -> tujuan tersibuk."""
    df = _run(
        f"""SELECT PULocationID AS pu_zone_id, DOLocationID AS do_zone_id,
                   COUNT(*) AS trips,
                   AVG(total_amount) AS avg_fare,
                   AVG(trip_distance) AS avg_distance
            FROM trips
            WHERE {_where(f, valid_only)} AND PULocationID IS NOT NULL AND DOLocationID IS NOT NULL
            GROUP BY 1, 2 ORDER BY trips DESC LIMIT {int(n)}"""
    )
    routes = [
        f"{zone_label(int(a))} → {zone_label(int(b))}"
        for a, b in zip(df["pu_zone_id"].to_list(), df["do_zone_id"].to_list())
    ]
    return df.with_columns(pl.Series("route", routes, dtype=pl.String))


# ----------------------------------------------------------------------------
# Tab 4: tabel detail
# ----------------------------------------------------------------------------
def trip_details(
    f: Filters,
    limit: int = 500,
    order_by: str = "tpep_pickup_datetime",
    descending: bool = False,
    valid_only: bool = False,
) -> pl.DataFrame:
    """Cuplikan baris perjalanan (dibatasi) + durasi, kecepatan, label pembayaran/tarif."""
    _check(order_by, DETAIL_ORDER_COLUMNS, "order_by")
    limit = min(int(limit), 100_000)
    direction = "DESC" if descending else "ASC"
    df = _run(
        f"""SELECT tpep_pickup_datetime, tpep_dropoff_datetime, PULocationID, DOLocationID,
                   passenger_count, trip_distance, RatecodeID, payment_type,
                   fare_amount, tip_amount, total_amount
            FROM trips WHERE {_where(f, valid_only)}
            ORDER BY {order_by} {direction} LIMIT {limit}"""
    )
    return add_trip_columns(df)