from __future__ import annotations

import os
import shutil
import urllib.request
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import NamedTuple

import polars as pl

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FILE_PATTERN = "yellow_tripdata_2025-*.parquet"
DEFAULT_URL_TEMPLATE = (
    "https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2025-{month:02d}.parquet"
)
DEFAULT_HF_DATASET = "Nizar-186/nyc-taxi-processed-2025"

MIN_DATE = date(2025, 1, 1)
MAX_DATE = date(2025, 12, 31)

ZONE_IDS = list(range(1, 266))

PAYMENT_LABELS = {
    0: "Flex Fare Trip",
    1: "Credit Card",
    2: "Cash",
    3: "No Charge",
    4: "Dispute",
    5: "Unknown",
    6: "Voided Trip",
}

RATECODE_LABELS = {
    1: "Standard Rate",
    2: "JFK",
    3: "Newark",
    4: "Nassau or Westchester",
    5: "Negotiated Fare",
    6: "Group Ride",
    99: "Null/Unknown",
}

PAYMENT_LABELS_ID = {
    0: "Perjalanan tarif fleksibel",
    1: "Kartu kredit",
    2: "Tunai",
    3: "Tanpa biaya",
    4: "Sengketa pembayaran",
    5: "Tidak diketahui",
    6: "Perjalanan dibatalkan",
}

RATECODE_LABELS_ID = {
    1: "Tarif standar",
    2: "JFK",
    3: "Newark",
    4: "Nassau / Westchester",
    5: "Tarif kesepakatan",
    6: "Perjalanan grup",
    99: "Tidak diketahui",
}

DOW_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

TRIP_COLUMNS = [
    "VendorID",
    "tpep_pickup_datetime",
    "tpep_dropoff_datetime",
    "passenger_count",
    "trip_distance",
    "RatecodeID",
    "store_and_fwd_flag",
    "PULocationID",
    "DOLocationID",
    "payment_type",
    "fare_amount",
    "extra",
    "mta_tax",
    "tip_amount",
    "tolls_amount",
    "improvement_surcharge",
    "total_amount",
    "congestion_surcharge",
    "Airport_fee",
    "cbd_congestion_fee",
]


class Filters(NamedTuple):
    start: str  
    end: str  
    pickup_zones: tuple = ()
    dropoff_zones: tuple = ()
    payment_types: tuple = ()
    rate_codes: tuple = ()


VALID_PAYMENT_TYPES = frozenset(PAYMENT_LABELS)
VALID_RATE_CODES = frozenset(RATECODE_LABELS)


def validate_filters(f: Filters) -> Filters:
    """Validasi filter sebelum nilainya masuk ke SQL."""
    try:
        start = date.fromisoformat(f.start)
        end = date.fromisoformat(f.end)
    except (TypeError, ValueError) as exc:
        raise ValueError("Tanggal filter harus berformat YYYY-MM-DD") from exc
    if start > end:
        raise ValueError("Tanggal mulai tidak boleh setelah tanggal akhir")

    for name, values, allowed in (
        ("pickup_zones", f.pickup_zones, set(ZONE_IDS)),
        ("dropoff_zones", f.dropoff_zones, set(ZONE_IDS)),
        ("payment_types", f.payment_types, VALID_PAYMENT_TYPES),
        ("rate_codes", f.rate_codes, VALID_RATE_CODES),
    ):
        for value in values:
            try:
                numeric = int(value)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"{name} berisi nilai non-numerik: {value!r}") from exc
            if numeric not in allowed:
                raise ValueError(f"{name} berisi nilai di luar daftar yang didukung: {value!r}")
    return f


def payment_label(code: int) -> str:
    return f"{code} - {PAYMENT_LABELS_ID.get(code, 'Tidak diketahui')}"


def ratecode_label(code: int) -> str:
    return f"{code} - {RATECODE_LABELS_ID.get(code, 'Tidak diketahui')}"


def _in_clause(column: str, values: tuple) -> str:
    items = ",".join(str(int(v)) for v in values)
    return f"{column} IN ({items})"


def build_where_params(f: Filters) -> tuple[str, list[object]]:
    """Susun klausa WHERE dengan placeholder ? dan daftar parameter terikat."""
    validate_filters(f)
    start = date.fromisoformat(f.start)
    end_exclusive = date.fromisoformat(f.end) + timedelta(days=1)
    conditions = [
        "tpep_pickup_datetime >= ?",
        "tpep_pickup_datetime < ?",
    ]
    params: list[object] = [
        datetime.combine(start, time.min),
        datetime.combine(end_exclusive, time.min),
    ]
    for column, values in (
        ("PULocationID", f.pickup_zones),
        ("DOLocationID", f.dropoff_zones),
        ("payment_type", f.payment_types),
        ("RatecodeID", f.rate_codes),
    ):
        if values:
            placeholders = ",".join("?" for _ in values)
            conditions.append(f"{column} IN ({placeholders})")
            params.extend(int(value) for value in values)
    return " AND ".join(conditions), params


def build_where(f: Filters) -> str:
    validate_filters(f)
    start = date.fromisoformat(f.start)
    end_exclusive = date.fromisoformat(f.end) + timedelta(days=1)
    conditions = [
        f"tpep_pickup_datetime >= TIMESTAMP '{start.isoformat()} 00:00:00'",
        f"tpep_pickup_datetime < TIMESTAMP '{end_exclusive.isoformat()} 00:00:00'",
    ]
    if f.pickup_zones:
        conditions.append(_in_clause("PULocationID", f.pickup_zones))
    if f.dropoff_zones:
        conditions.append(_in_clause("DOLocationID", f.dropoff_zones))
    if f.payment_types:
        conditions.append(_in_clause("payment_type", f.payment_types))
    if f.rate_codes:
        conditions.append(_in_clause("RatecodeID", f.rate_codes))
    return " AND ".join(conditions)


# ----------------------------------------------------------------------------
# Pemuat data
# ----------------------------------------------------------------------------
def get_data_dir() -> Path:
    return Path(os.environ.get("ABD_DATA_DIR", str(PROJECT_ROOT / "data")))


def hf_dataset_id() -> str:
    """ID dataset Hugging Face (env ABD_HF_DATASET menimpa default)."""
    return os.environ.get("ABD_HF_DATASET", DEFAULT_HF_DATASET).strip() or DEFAULT_HF_DATASET


def hf_pattern() -> str:
    """Pola glob Parquet publik di Hugging Face untuk dibaca DuckDB."""
    return f"hf://datasets/{hf_dataset_id()}/*.parquet"


def use_local_data() -> bool:
    """True jika mode data lokal dipilih lewat ABD_DATA_DIR atau ABD_USE_LOCAL=1."""
    return bool(os.environ.get("ABD_DATA_DIR")) or os.environ.get("ABD_USE_LOCAL") == "1"


def glob_pattern() -> str:
    """Pola glob dengan forward slash (aman untuk DuckDB di Windows) dan kutip ter-escape."""
    return f"{get_data_dir().as_posix()}/{FILE_PATTERN}".replace("'", "''")


def selected_months() -> list[int]:
    raw = os.environ.get("ABD_MONTHS", "").strip()
    if not raw:
        return list(range(1, 13))
    months = sorted(
        {int(x) for x in raw.split(",") if x.strip().isdigit() and 1 <= int(x) <= 12}
    )
    return months or list(range(1, 13))


def _download_file(url: str, dest: Path) -> None:
    tmp = dest.with_suffix(dest.suffix + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": "abd-tugas2/1.0"})
    with urllib.request.urlopen(request, timeout=120) as response, open(tmp, "wb") as fh:
        shutil.copyfileobj(response, fh, length=1024 * 1024)
    os.replace(tmp, dest)


def ensure_data() -> list[Path]:
    data_dir = get_data_dir()
    data_dir.mkdir(parents=True, exist_ok=True)

    template = os.environ.get("ABD_DATA_URL_TEMPLATE", DEFAULT_URL_TEMPLATE)
    months = selected_months()
    errors: list[str] = []
    files = []
    for month in months:
        dest = data_dir / f"yellow_tripdata_2025-{month:02d}.parquet"
        if not dest.is_file():
            try:
                _download_file(template.format(month=month), dest)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"bulan {month:02d}: {exc}")
        if dest.is_file():
            files.append(dest)

    if not files:
        raise RuntimeError(
            "Tidak ada file Parquet di folder data dan unduhan otomatis gagal. "
            + "; ".join(errors)
        )
    if errors:
        raise RuntimeError(
            "Dataset 2025 tidak lengkap untuk bulan yang diminta. " + "; ".join(errors)
        )
    return files


# ----------------------------------------------------------------------------
# Transformasi Polars
# ----------------------------------------------------------------------------
def add_trip_columns(df: pl.DataFrame) -> pl.DataFrame:
    """Tambah durasi perjalanan (menit) dan label payment/rate code."""
    return df.with_columns(
        (
            (pl.col("tpep_dropoff_datetime") - pl.col("tpep_pickup_datetime")).dt.total_seconds()
            / 60.0
        )
        .round(2)
        .alias("trip_duration_min"),
        pl.col("payment_type")
        .cast(pl.Int64, strict=False)
        .replace_strict(PAYMENT_LABELS_ID, default="Tidak diketahui", return_dtype=pl.String)
        .alias("payment_label"),
        pl.col("RatecodeID")
        .cast(pl.Int64, strict=False)
        .replace_strict(RATECODE_LABELS_ID, default="Tidak diketahui", return_dtype=pl.String)
        .alias("rate_code_label"),
    )


def moving_average(
    df: pl.DataFrame, value_col: str, window: int, out_col: str = "moving_avg"
) -> pl.DataFrame:
    return df.with_columns(pl.col(value_col).rolling_mean(window_size=window).alias(out_col))


def fmt_int(value: float) -> str:
    return f"{int(value):,}"


def fmt_money(value: float) -> str:
    return f"${value:,.2f}"


def format_peak(dow: int, hour: int) -> str:
    return f"{DOW_NAMES[int(dow) - 1]} {int(hour):02d}:00-{(int(hour) + 1) % 24:02d}:00"
