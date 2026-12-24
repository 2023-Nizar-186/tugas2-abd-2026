from __future__ import annotations

import math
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
from src.utils import (
    Filters,
    build_where_params,
    ensure_data,
    hf_pattern,
    payment_label,
    ratecode_label,
    use_local_data,
)
from src.zones import ZONE_LOOKUP_PATH, zone_label

_lock = threading.Lock()
_con: duckdb.DuckDBPyConnection | None = None
_precomputed_anomaly: bool | None = None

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
ANOMALY_RULES = {
    LBL_NEG_FARE: "total_amount < 0",
    LBL_ZERO_DIST: "(trip_distance = 0 AND total_amount > 0)",
    LBL_NEG_DUR: f"{DURATION_MIN} < 0",
    LBL_LONG_DUR: f"{DURATION_MIN} > {MAX_DURATION_MIN}",
    LBL_FAR: f"trip_distance > {MAX_DISTANCE_MILES}",
    LBL_HIGH_FARE: f"total_amount > {MAX_FARE_USD}",
}
ANY_ANOMALY = " OR ".join(f"({condition})" for condition in ANOMALY_RULES.values())
VALID_TRIP = f"NOT COALESCE({ANY_ANOMALY}, FALSE)"


def _parquet_source() -> str:
    if use_local_data():
        files = ensure_data()
        path_literals = []
        for path in files:
            escaped_path = path.resolve().as_posix().replace("'", "''")
            path_literals.append(f"'{escaped_path}'")
        return f"[{', '.join(path_literals)}]"
    pattern = hf_pattern().replace("'", "''")
    return f"'{pattern}'"


def get_connection() -> duckdb.DuckDBPyConnection:
    global _con, _precomputed_anomaly
    with _lock:
        if _con is None:
            source = _parquet_source()
            con = duckdb.connect(":memory:")
            con.execute("SET enable_http_metadata_cache = true")
            con.execute("SET parquet_metadata_cache = true")
            con.execute(
                f"CREATE VIEW trips AS SELECT * FROM "
                f"read_parquet({source}, union_by_name = true)"
            )
            if ZONE_LOOKUP_PATH.is_file():
                zone_path = ZONE_LOOKUP_PATH.resolve().as_posix().replace("'", "''")
                con.execute(
                    "CREATE VIEW taxi_zones AS "
                    f"SELECT * FROM read_csv_auto('{zone_path}', header = true)"
                )
            else:
                con.execute(
                    "CREATE VIEW taxi_zones AS SELECT "
                    "CAST(NULL AS INTEGER) AS LocationID, "
                    "'Unknown' AS Borough, 'Unknown zone' AS Zone, "
                    "'Unknown' AS service_zone WHERE FALSE"
                )
            _con = con
            _precomputed_anomaly = None
        return _con


def reset_connection() -> None:
    global _con, _precomputed_anomaly
    with _lock:
        if _con is not None:
            _con.close()
        _con = None
        _precomputed_anomaly = None


def _run(sql: str, params: list[object] | tuple[object, ...] | None = None) -> pl.DataFrame:
    cursor = get_connection().cursor()
    try:
        if params:
            return cursor.sql(sql, params=list(params)).pl()
        return cursor.sql(sql).pl()
    finally:
        cursor.close()


def _has_precomputed_anomaly() -> bool:
    global _precomputed_anomaly
    if _precomputed_anomaly is None:
        columns = set(_run("DESCRIBE trips")["column_name"].to_list())
        _precomputed_anomaly = "is_anomaly" in columns
    return _precomputed_anomaly


def _valid_trip_condition() -> str:
    if _has_precomputed_anomaly():
        return "NOT COALESCE(is_anomaly, FALSE)"
    return VALID_TRIP


def _anomaly_condition() -> str:
    if _has_precomputed_anomaly():
        return "COALESCE(is_anomaly, FALSE)"
    return f"({ANY_ANOMALY})"


def _where(filters: Filters, valid_only: bool = True) -> tuple[str, list[object]]:
    base, params = build_where_params(filters)
    condition = f"{base} AND {_valid_trip_condition()}" if valid_only else base
    return condition, params


def _check(value, allowed, name: str) -> None:
    if value not in allowed:
        raise ValueError(f"{name} harus salah satu dari {list(allowed)}, bukan {value!r}")


def _positive_limit(value: int, name: str, maximum: int) -> int:
    limit = int(value)
    if limit < 1:
        raise ValueError(f"{name} harus >= 1")
    return min(limit, maximum)


def _with_zone_label(df: pl.DataFrame, column: str, output: str) -> pl.DataFrame:
    labels = [zone_label(int(zone)) for zone in df[column].to_list()]
    return df.with_columns(pl.Series(output, labels, dtype=pl.String))


def dataset_overview() -> dict:
    row = _run(
        f"""SELECT CAST(SUM(row_group_num_rows) AS BIGINT) AS total_rows,
                   MIN(CAST(stats_min_value AS TIMESTAMP)) AS min_pickup,
                   MAX(CAST(stats_max_value AS TIMESTAMP)) AS max_pickup
            FROM parquet_metadata({_parquet_source()})
            WHERE path_in_schema = 'tpep_pickup_datetime'"""
    ).row(0, named=True)
    if row["total_rows"] is None:
        return _run(
            """SELECT COUNT(*) AS total_rows,
                      MIN(tpep_pickup_datetime) AS min_pickup,
                      MAX(tpep_pickup_datetime) AS max_pickup
               FROM trips"""
        ).row(0, named=True)
    if row["min_pickup"] is None or row["max_pickup"] is None:
        bounds = _run(
            """SELECT MIN(tpep_pickup_datetime) AS min_pickup,
                      MAX(tpep_pickup_datetime) AS max_pickup
               FROM trips"""
        ).row(0, named=True)
        row.update(bounds)
    return dict(row)


def filter_options() -> dict:
    values = _run(
        """SELECT kind, value FROM (
               SELECT CASE
                          WHEN GROUPING(payment_type) = 0 THEN 'payment_types'
                          WHEN GROUPING(RatecodeID) = 0 THEN 'rate_codes'
                          WHEN GROUPING(PULocationID) = 0 THEN 'pickup_zones'
                          ELSE 'dropoff_zones'
                      END AS kind,
                      CASE
                          WHEN GROUPING(payment_type) = 0 THEN CAST(payment_type AS INTEGER)
                          WHEN GROUPING(RatecodeID) = 0 THEN CAST(RatecodeID AS INTEGER)
                          WHEN GROUPING(PULocationID) = 0 THEN CAST(PULocationID AS INTEGER)
                          ELSE CAST(DOLocationID AS INTEGER)
                      END AS value
               FROM trips
               GROUP BY GROUPING SETS (
                   (payment_type), (RatecodeID), (PULocationID), (DOLocationID)
               )
           )
           WHERE value IS NOT NULL"""
    )
    options = {}
    for key in ("payment_types", "rate_codes", "pickup_zones", "dropoff_zones"):
        options[key] = sorted(values.filter(pl.col("kind") == key)["value"].to_list())
    return options


def filter_option_labels() -> dict:
    """Versi filter yang siap ditampilkan: label bisnis tetap menyimpan ID."""
    options = filter_options()
    return {
        **options,
        "payment_type_labels": {
            int(code): payment_label(int(code))
            for code in options["payment_types"]
        },
        "rate_code_labels": {
            int(code): ratecode_label(int(code))
            for code in options["rate_codes"]
        },
    }


def kpi_summary(filters: Filters, valid_only: bool = True) -> dict:
    where_sql, params = _where(filters, valid_only)
    row = _run(
        f"""SELECT COUNT(*) AS total_trips,
                   AVG(total_amount) AS avg_fare,
                   AVG(trip_distance) AS avg_distance,
                   SUM(total_amount) AS total_revenue
            FROM trips WHERE {where_sql}""",
        params,
    ).row(0, named=True)
    result = {key: value if value is not None else 0 for key, value in row.items()}
    result["avg_total_payment"] = result["avg_fare"]
    result["avg_distance_miles"] = result["avg_distance"]
    return result


def mobility_summary(filters: Filters) -> dict:
    """Ringkasan bisnis tunggal untuk KPI, kualitas data, dan konteks hasil."""
    all_kpi = kpi_summary(filters, valid_only=False)
    clean_kpi = kpi_summary(filters, valid_only=True)
    anomalous = anomaly_unique_count(filters)
    total = int(all_kpi["total_trips"])
    clean = int(clean_kpi["total_trips"])
    return {
        **clean_kpi,
        "all_trips": total,
        "normal_trips": clean,
        "anomalous_trips": anomalous,
        "anomaly_rate": anomalous / total * 100 if total else 0.0,
        "valid_only": True,
        "excluded_anomalies": max(total - clean, 0),
    }


def kpi_and_peak(filters: Filters, valid_only: bool = True) -> tuple[dict, pl.DataFrame]:
    where_sql, params = _where(filters, valid_only)
    rows = _run(
        f"""WITH base AS (
                SELECT isodow(tpep_pickup_datetime) AS pickup_dow,
                       hour(tpep_pickup_datetime) AS pickup_hour,
                       total_amount, trip_distance
                FROM trips WHERE {where_sql}
            )
            SELECT pickup_dow, pickup_hour,
                   COUNT(*) AS trips,
                   AVG(total_amount) AS avg_fare,
                   AVG(trip_distance) AS avg_distance,
                   SUM(total_amount) AS total_revenue
            FROM base
            GROUP BY GROUPING SETS ((pickup_dow, pickup_hour), ())
            ORDER BY 1 NULLS LAST, 2 NULLS LAST""",
        params,
    )
    summary = rows.filter(pl.col("pickup_dow").is_null()).row(0, named=True)
    counts = rows.filter(pl.col("pickup_dow").is_not_null()).select(
        "pickup_dow", "pickup_hour", "trips"
    )
    kpi = {
        "total_trips": summary["trips"] or 0,
        "avg_fare": summary["avg_fare"] if summary["avg_fare"] is not None else 0,
        "avg_distance": summary["avg_distance"]
        if summary["avg_distance"] is not None
        else 0,
        "total_revenue": summary["total_revenue"]
        if summary["total_revenue"] is not None
        else 0,
    }
    return kpi, counts


def trips_by_period(
    filters: Filters, grain: str = "day", valid_only: bool = True
) -> pl.DataFrame:
    _check(grain, GRAINS, "grain")
    where_sql, params = _where(filters, valid_only)
    return _run(
        f"""SELECT date_trunc('{grain}', tpep_pickup_datetime) AS period,
                   COUNT(*) AS trips,
                   AVG(total_amount) AS avg_fare,
                   AVG(trip_distance) AS avg_distance,
                   SUM(total_amount) AS revenue
            FROM trips WHERE {where_sql}
            GROUP BY 1 ORDER BY 1""",
        params,
    )


def daily_trend(
    filters: Filters, window: int = 7, valid_only: bool = True
) -> pl.DataFrame:
    window = int(window)
    if window < 1:
        raise ValueError("window harus >= 1")
    where_sql, params = _where(filters, valid_only)
    daily = _run(
        f"""WITH grouped AS (
                SELECT CAST(tpep_pickup_datetime AS DATE) AS day,
                       COUNT(*) AS trips,
                       AVG(total_amount) AS avg_fare,
                       SUM(total_amount) AS revenue
                FROM trips WHERE {where_sql}
                GROUP BY 1
            )
            SELECT day, trips, avg_fare, revenue,
                   CAST(SUM(trips) OVER (ORDER BY day) AS BIGINT) AS cum_trips,
                   AVG(trips) OVER (
                       ORDER BY day ROWS BETWEEN {window - 1} PRECEDING AND CURRENT ROW
                   ) AS trips_ma
            FROM grouped ORDER BY day""",
        params,
    )
    return moving_average(daily, "avg_fare", window, "avg_fare_ma")


def hourly_pattern(filters: Filters, valid_only: bool = True) -> pl.DataFrame:
    where_sql, params = _where(filters, valid_only)
    return _run(
        f"""SELECT hour(tpep_pickup_datetime) AS pickup_hour,
                   COUNT(*) AS trips,
                   AVG(total_amount) AS avg_fare,
                   AVG(trip_distance) AS avg_distance
            FROM trips WHERE {where_sql}
            GROUP BY 1 ORDER BY 1""",
        params,
    )


def dow_hour_counts(filters: Filters, valid_only: bool = True) -> pl.DataFrame:
    where_sql, params = _where(filters, valid_only)
    return _run(
        f"""SELECT isodow(tpep_pickup_datetime) AS pickup_dow,
                   hour(tpep_pickup_datetime) AS pickup_hour,
                   COUNT(*) AS trips
            FROM trips WHERE {where_sql}
            GROUP BY 1, 2 ORDER BY 1, 2""",
        params,
    )


def _histogram(
    filters: Filters,
    column: str,
    bin_width: float,
    maximum: float,
    valid_only: bool,
) -> pl.DataFrame:
    _check(column, METRIC_COLUMNS, "column")
    width, upper = float(bin_width), float(maximum)
    if not math.isfinite(width) or not math.isfinite(upper) or width <= 0 or upper <= 0:
        raise ValueError("bin_width dan maximum harus berupa angka finite > 0")
    where_sql, where_params = _where(filters, valid_only)
    counts = _run(
        f"""SELECT CAST(floor({column} / ?) * ? AS DOUBLE) AS bin_start,
                   COUNT(*) AS trips
            FROM trips
            WHERE {where_sql} AND {column} >= ? AND {column} < ?
            GROUP BY 1 ORDER BY 1""",
        [width, width, *where_params, 0.0, upper],
    )
    return counts.with_columns((pl.col("bin_start") + width).alias("bin_end"))


def fare_histogram(
    filters: Filters,
    bin_width: float = 5,
    max_fare: float = 100,
    valid_only: bool = True,
) -> pl.DataFrame:
    return _histogram(filters, "total_amount", bin_width, max_fare, valid_only)


def distance_histogram(
    filters: Filters,
    bin_width: float = 2,
    max_distance: float = 60,
    valid_only: bool = True,
) -> pl.DataFrame:
    return _histogram(filters, "trip_distance", bin_width, max_distance, valid_only)


def distribution_stats(
    filters: Filters, column: str = "total_amount", valid_only: bool = False
) -> pl.DataFrame:
    _check(column, METRIC_COLUMNS, "column")
    where_sql, params = _where(filters, valid_only)
    stats = _run(
        f"""SELECT COUNT({column}) AS n,
                   MIN({column}) AS min,
                   approx_quantile({column}, 0.25) AS q1,
                   approx_quantile({column}, 0.50) AS median,
                   approx_quantile({column}, 0.75) AS q3,
                   approx_quantile({column}, 0.95) AS p95,
                   MAX({column}) AS max,
                   AVG({column}) AS mean,
                   STDDEV_SAMP({column}) AS std
            FROM trips WHERE {where_sql}""",
        params,
    )
    stats = stats.with_columns((pl.col("q3") - pl.col("q1")).alias("iqr"))
    return stats.with_columns(
        pl.max_horizontal(pl.col("min"), pl.col("q1") - 1.5 * pl.col("iqr")).alias(
            "lower_fence"
        ),
        pl.min_horizontal(pl.col("max"), pl.col("q3") + 1.5 * pl.col("iqr")).alias(
            "upper_fence"
        ),
    )


def anomaly_summary(filters: Filters) -> pl.DataFrame:
    columns = ", ".join(
        f'COUNT(*) FILTER (WHERE {condition}) AS "{label}"'
        for label, condition in ANOMALY_RULES.items()
    )
    where_sql, params = build_where_params(filters)
    wide = _run(f"SELECT {columns} FROM trips WHERE {where_sql}", params)
    return wide.unpivot(variable_name="reason", value_name="trips").sort(
        "trips", descending=True
    )


def anomaly_unique_count(filters: Filters) -> int:
    where_sql, params = build_where_params(filters)
    row = _run(
        f"""SELECT COUNT(*) AS unique_anomalies FROM trips
            WHERE {where_sql} AND {_anomaly_condition()}""",
        params,
    ).row(0, named=True)
    return int(row["unique_anomalies"])


def anomaly_samples(filters: Filters, limit: int = 200) -> pl.DataFrame:
    limit = _positive_limit(limit, "limit", 10_000)
    where_sql, params = build_where_params(filters)
    sample = _run(
        f"""SELECT tpep_pickup_datetime, tpep_dropoff_datetime, PULocationID, DOLocationID,
                   pu.Zone AS pickup_zone, pu.Borough AS pickup_borough,
                   dz.Zone AS dropoff_zone, dz.Borough AS dropoff_borough,
                   trip_distance, fare_amount, total_amount, payment_type, RatecodeID
            FROM trips
            LEFT JOIN taxi_zones pu ON pu.LocationID = PULocationID
            LEFT JOIN taxi_zones dz ON dz.LocationID = DOLocationID
            WHERE {where_sql} AND {_anomaly_condition()}
            ORDER BY abs(total_amount) DESC NULLS LAST
            LIMIT ?""",
        [*params, limit],
    )
    return flag_anomalies(sample)


def top_zones(
    filters: Filters,
    kind: str = "pickup",
    n: int | None = 15,
    valid_only: bool = True,
) -> pl.DataFrame:
    _check(kind, ZONE_COLUMNS, "kind")
    column = ZONE_COLUMNS[kind]
    where_sql, where_params = _where(filters, valid_only)
    params = list(where_params)
    limit_clause = ""
    if n is not None:
        limit_clause = "LIMIT ?"
        params.append(_positive_limit(n, "n", 265))
    zones = _run(
        f"""WITH grouped AS (
                SELECT {column} AS zone_id,
                   COUNT(*) AS trips,
                   AVG(total_amount) AS avg_fare,
                   AVG(trip_distance) AS avg_distance,
                   SUM(total_amount) AS revenue
                FROM trips WHERE {where_sql} AND {column} IS NOT NULL
                GROUP BY 1
             ), totals AS (SELECT SUM(trips) AS total_trips FROM grouped)
             SELECT g.*, g.trips * 100.0 / NULLIF(t.total_trips, 0) AS share_of_selection,
                    COALESCE(z.Zone, 'Zone ' || CAST(g.zone_id AS VARCHAR)) AS zone_name,
                    COALESCE(z.Borough, 'Unknown') AS borough,
                    COALESCE(z.service_zone, 'Unknown') AS service_zone,
                    COALESCE(z.Zone, 'Zone ' || CAST(g.zone_id AS VARCHAR)) ||
                        ' (' || COALESCE(z.Borough, 'Unknown') || ')' AS zone
             FROM grouped g CROSS JOIN totals t
             LEFT JOIN taxi_zones z ON z.LocationID = g.zone_id
             ORDER BY trips DESC {limit_clause}""",
        params,
    )
    return zones


def top_routes(
    filters: Filters, n: int = 15, valid_only: bool = True
) -> pl.DataFrame:
    limit = _positive_limit(n, "n", 10_000)
    where_sql, params = _where(filters, valid_only)
    routes = _run(
        f"""WITH grouped AS (
                SELECT PULocationID AS pu_zone_id, DOLocationID AS do_zone_id,
                   COUNT(*) AS trips,
                   AVG(total_amount) AS avg_fare,
                   AVG(trip_distance) AS avg_distance
                FROM trips
                WHERE {where_sql}
                  AND PULocationID IS NOT NULL AND DOLocationID IS NOT NULL
                GROUP BY 1, 2
             ), totals AS (SELECT SUM(trips) AS total_trips FROM grouped)
             SELECT g.*, g.trips * 100.0 / NULLIF(t.total_trips, 0) AS share_of_selection,
                    COALESCE(p.Zone, 'Zone ' || CAST(g.pu_zone_id AS VARCHAR)) AS pickup_zone,
                    COALESCE(p.Borough, 'Unknown') AS pickup_borough,
                    COALESCE(d.Zone, 'Zone ' || CAST(g.do_zone_id AS VARCHAR)) AS dropoff_zone,
                    COALESCE(d.Borough, 'Unknown') AS dropoff_borough
             FROM grouped g CROSS JOIN totals t
             LEFT JOIN taxi_zones p ON p.LocationID = g.pu_zone_id
             LEFT JOIN taxi_zones d ON d.LocationID = g.do_zone_id
             ORDER BY trips DESC LIMIT ?""",
        [*params, limit],
    )
    labels = [
        f"{pickup} ({pickup_borough}) → {dropoff} ({dropoff_borough})"
        for pickup, pickup_borough, dropoff, dropoff_borough in zip(
            routes["pickup_zone"].to_list(),
            routes["pickup_borough"].to_list(),
            routes["dropoff_zone"].to_list(),
            routes["dropoff_borough"].to_list(),
        )
    ]
    return routes.with_columns(pl.Series("route", labels, dtype=pl.String))


def trip_details(
    filters: Filters,
    limit: int = 500,
    order_by: str = "tpep_pickup_datetime",
    descending: bool = False,
    valid_only: bool = False,
) -> pl.DataFrame:
    _check(order_by, DETAIL_ORDER_COLUMNS, "order_by")
    row_limit = _positive_limit(limit, "limit", 100_000)
    direction = "DESC" if descending else "ASC"
    where_sql, params = _where(filters, valid_only)
    details = _run(
        f"""SELECT trips.tpep_pickup_datetime, trips.tpep_dropoff_datetime,
                   trips.PULocationID, trips.DOLocationID,
                   pu.Zone AS pickup_zone, pu.Borough AS pickup_borough,
                   dz.Zone AS dropoff_zone, dz.Borough AS dropoff_borough,
                   trips.passenger_count, trips.trip_distance, trips.RatecodeID,
                   trips.payment_type, trips.fare_amount, trips.tip_amount,
                   trips.total_amount
             FROM trips
             LEFT JOIN taxi_zones pu ON pu.LocationID = trips.PULocationID
             LEFT JOIN taxi_zones dz ON dz.LocationID = trips.DOLocationID
             WHERE {where_sql}
            ORDER BY {order_by} {direction} LIMIT ?""",
        [*params, row_limit],
    )
    return add_trip_columns(details)
