"""Transformasi Polars: fitur perjalanan, label, deteksi anomali, dan moving average."""

from __future__ import annotations

import polars as pl

from src.utils import PAYMENT_LABELS, RATECODE_LABELS

# Ambang anomali. Dipakai bersama oleh src/queries.py (SQL) dan flag_anomalies (Polars)
# agar kedua sisi selalu konsisten.
MAX_DISTANCE_MILES = 100
MAX_FARE_USD = 500
MAX_DURATION_MIN = 24 * 60

LBL_NEG_FARE = "Total amount negatif"
LBL_ZERO_DIST = "Jarak nol, tarif > 0"
LBL_NEG_DUR = "Durasi negatif"
LBL_LONG_DUR = f"Durasi > {MAX_DURATION_MIN // 60} jam"
LBL_FAR = f"Jarak > {MAX_DISTANCE_MILES} mil"
LBL_HIGH_FARE = f"Total amount > ${MAX_FARE_USD}"
ANOMALY_LABELS = [LBL_NEG_FARE, LBL_ZERO_DIST, LBL_NEG_DUR, LBL_LONG_DUR, LBL_FAR, LBL_HIGH_FARE]


def add_trip_columns(df: pl.DataFrame) -> pl.DataFrame:
    """Tambah durasi (menit), fitur waktu, kecepatan rata-rata, dan label payment/rate code.

    Kolom baru: trip_duration_min, pickup_hour, pickup_dow (1=Senin..7=Minggu),
    pickup_month, avg_speed_mph (jika ada trip_distance), payment_label, rate_code_label.
    """
    out = df.with_columns(
        (
            (pl.col("tpep_dropoff_datetime") - pl.col("tpep_pickup_datetime")).dt.total_seconds()
            / 60.0
        )
        .round(2)
        .alias("trip_duration_min"),
        pl.col("tpep_pickup_datetime").dt.hour().alias("pickup_hour"),
        pl.col("tpep_pickup_datetime").dt.weekday().alias("pickup_dow"),
        pl.col("tpep_pickup_datetime").dt.month().alias("pickup_month"),
        pl.col("payment_type")
        .cast(pl.Int64, strict=False)
        .replace_strict(PAYMENT_LABELS, default="Other", return_dtype=pl.String)
        .alias("payment_label"),
        pl.col("RatecodeID")
        .cast(pl.Int64, strict=False)
        .replace_strict(RATECODE_LABELS, default="Other", return_dtype=pl.String)
        .alias("rate_code_label"),
    )
    if "trip_distance" in out.columns:
        out = out.with_columns(
            pl.when(pl.col("trip_duration_min") > 0)
            .then(pl.col("trip_distance") / (pl.col("trip_duration_min") / 60.0))
            .otherwise(None)
            .round(2)
            .alias("avg_speed_mph")
        )
    return out


def flag_anomalies(df: pl.DataFrame) -> pl.DataFrame:
    """Tandai perjalanan tidak wajar: kolom `anomaly_reason` (teks) dan `is_anomaly` (bool).

    Butuh kolom total_amount dan trip_distance. Durasi dihitung otomatis bila belum ada.
    """
    if "trip_duration_min" not in df.columns:
        df = add_trip_columns(df)

    rules = {
        LBL_NEG_FARE: pl.col("total_amount") < 0,
        LBL_ZERO_DIST: (pl.col("trip_distance") == 0) & (pl.col("total_amount") > 0),
        LBL_NEG_DUR: pl.col("trip_duration_min") < 0,
        LBL_LONG_DUR: pl.col("trip_duration_min") > MAX_DURATION_MIN,
        LBL_FAR: pl.col("trip_distance") > MAX_DISTANCE_MILES,
        LBL_HIGH_FARE: pl.col("total_amount") > MAX_FARE_USD,
    }
    reasons = [pl.when(cond).then(pl.lit(label)) for label, cond in rules.items()]
    return df.with_columns(
        pl.concat_list(reasons).list.drop_nulls().list.join(", ").alias("anomaly_reason")
    ).with_columns((pl.col("anomaly_reason") != "").alias("is_anomaly"))


def moving_average(
    df: pl.DataFrame, value_col: str, window: int, out_col: str = "moving_avg"
) -> pl.DataFrame:
    """Rata-rata bergerak sederhana. `window - 1` baris pertama bernilai null."""
    return df.with_columns(pl.col(value_col).rolling_mean(window_size=window).alias(out_col))


def clean_trips(df: pl.DataFrame) -> pl.DataFrame:
    """Buang baris tanpa kolom kunci dan baris anomali. Mengembalikan kolom aslinya saja."""
    key_cols = [
        "tpep_pickup_datetime",
        "tpep_dropoff_datetime",
        "trip_distance",
        "total_amount",
    ]
    flagged = flag_anomalies(df.drop_nulls(key_cols))
    return flagged.filter(~pl.col("is_anomaly")).drop("anomaly_reason", "is_anomaly")


def pivot_heatmap(counts: pl.DataFrame, values: str = "trips") -> pl.DataFrame:
    """Ubah hasil `queries.dow_hour_counts` (long) menjadi matriks 7 hari x 24 jam (wide).

    Kolom hasil: pickup_dow (1=Senin..7=Minggu), lalu "0".."23". Sel kosong diisi 0.
    """
    hour_cols = [str(h) for h in range(24)]
    if counts.is_empty():
        return pl.DataFrame(
            {"pickup_dow": list(range(1, 8)), **{c: [0] * 7 for c in hour_cols}}
        )
    counts = counts.with_columns(
        pl.col("pickup_dow").cast(pl.Int64), pl.col("pickup_hour").cast(pl.Int64)
    )
    wide = counts.pivot(
        on="pickup_hour", index="pickup_dow", values=values, aggregate_function="sum"
    )
    missing = [c for c in hour_cols if c not in wide.columns]
    wide = wide.with_columns([pl.lit(0, dtype=pl.Int64).alias(c) for c in missing])
    base = pl.DataFrame({"pickup_dow": list(range(1, 8))}, schema={"pickup_dow": pl.Int64})
    return base.join(wide.select(["pickup_dow", *hour_cols]), on="pickup_dow", how="left").fill_null(0)


def find_peak(counts: pl.DataFrame) -> tuple[int, int] | None:
    """Kombinasi (hari 1..7, jam 0..23) dengan trips tertinggi. Untuk utils.format_peak."""
    if counts.is_empty():
        return None
    row = counts.sort("trips", descending=True).row(0, named=True)
    return int(row["pickup_dow"]), int(row["pickup_hour"])