from __future__ import annotations
from datetime import date, timedelta

import polars as pl

from src import queries
from src.transform import find_peak
from src.utils import MAX_DATE, MIN_DATE, Filters

DAY_NAMES = {
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "id": ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"],
}
DAY_PARTS = {
    "en": ["late night", "morning", "midday", "afternoon", "evening"],
    "id": ["dini hari", "pagi", "siang", "sore", "malam"],
}

TEXT = {
    "en": {
        "empty": "No trips match the current filters.",
        "peak": "The busiest time is {when}, with {n} trips ({share}% of all trips in this selection).",
        "quiet": "The quietest hour of the day is {hour:02d}:00, with only {n} trips in total.",
        "weekend": "Weekends account for {share}% of trips; an even spread across the week would be {even}%.",
        "compare": "Compared with the previous {days} days ({start} – {end}), trips are {trips} and the average fare is {fare}.",
        "zone": "{zone} is the busiest pickup zone, with {share}% of trips.",
        "route": "The most frequent route is {route}, with {n} trips.",
        "anomaly": "{n} trips ({share}%) were flagged as anomalous (for example negative fares or impossible durations) and are excluded from the KPIs.",
        "anomaly_none": "No anomalous trips were detected for this selection.",
        "higher": "{pct}% higher",
        "lower": "{pct}% lower",
        "same": "about the same",
        "q_total": "The dataset has {total} records.",
        "q_outside": "{n} records ({pct}%) have a pickup date outside 2025 and are ignored by the dashboard.",
        "q_inside": "All records have a pickup date within 2025.",
        "q_anomaly": "Within 2025, {n} trips ({pct}%) are flagged as anomalous; the most common issue is “{rule}” ({count}).",
        "q_clean": "No anomalous trips were found within 2025.",
        "q_missing": "{n} trips ({pct}%) are missing passenger count or rate code.",
        "h": "{h} h {m} min",
        "min": "{m} min",
        "million": "million",
        "thousand": "thousand",
    },
    "id": {
        "empty": "Tidak ada perjalanan yang cocok dengan filter saat ini.",
        "peak": "Waktu tersibuk adalah {when}, dengan {n} perjalanan ({share}% dari seluruh perjalanan pada pilihan ini).",
        "quiet": "Jam paling sepi dalam sehari adalah {hour:02d}:00, dengan total hanya {n} perjalanan.",
        "weekend": "Akhir pekan menyumbang {share}% perjalanan; jika merata sepanjang minggu, porsinya {even}%.",
        "compare": "Dibandingkan {days} hari sebelumnya ({start} – {end}), jumlah perjalanan {trips} dan tarif rata-rata {fare}.",
        "zone": "{zone} adalah zona penjemputan tersibuk, dengan {share}% dari seluruh perjalanan.",
        "route": "Rute paling sering adalah {route}, sebanyak {n} perjalanan.",
        "anomaly": "{n} perjalanan ({share}%) ditandai tidak wajar (misalnya tarif negatif atau durasi mustahil) dan tidak dihitung dalam KPI.",
        "anomaly_none": "Tidak ditemukan perjalanan tidak wajar pada pilihan ini.",
        "higher": "{pct}% lebih tinggi",
        "lower": "{pct}% lebih rendah",
        "same": "hampir sama",
        "q_total": "Dataset berisi {total} catatan.",
        "q_outside": "{n} catatan ({pct}%) memiliki tanggal penjemputan di luar 2025 dan diabaikan dashboard.",
        "q_inside": "Seluruh catatan memiliki tanggal penjemputan di dalam 2025.",
        "q_anomaly": "Di dalam 2025, {n} perjalanan ({pct}%) ditandai tidak wajar; masalah tersering adalah “{rule}” ({count}).",
        "q_clean": "Tidak ada perjalanan tidak wajar di dalam 2025.",
        "q_missing": "{n} perjalanan ({pct}%) tidak memiliki jumlah penumpang atau kode tarif.",
        "h": "{h} jam {m} menit",
        "min": "{m} menit",
        "million": "juta",
        "thousand": "ribu",
    },
}


def _t(lang: str) -> dict:
    if lang not in TEXT:
        raise ValueError(f"lang harus salah satu dari {list(TEXT)}, bukan {lang!r}")
    return TEXT[lang]


def _num(value: float, lang: str, digits: int = 1) -> str:
    text = f"{value:.{digits}f}"
    return text.replace(".", ",") if lang == "id" else text


# ----------------------------------------------------------------------------
# Label yang mudah dibaca
# ----------------------------------------------------------------------------
def day_part(hour: int) -> int:
    hour = int(hour)
    if hour < 5:
        return 0
    if hour < 11:
        return 1
    if hour < 15:
        return 2
    if hour < 18:
        return 3
    return 4


def describe_peak(dow: int, hour: int, lang: str = "en") -> str:
    _t(lang)
    day = DAY_NAMES[lang][int(dow) - 1]
    part = DAY_PARTS[lang][day_part(hour)]
    return f"{day} {part} ({int(hour):02d}:00–{(int(hour) + 1) % 24:02d}:00)"


def human_number(value: float, lang: str = "en") -> str:
    t = _t(lang)
    value = float(value)
    if abs(value) >= 1_000_000:
        number, unit = value / 1_000_000, t["million"]
    elif abs(value) >= 1_000:
        number, unit = value / 1_000, t["thousand"]
    else:
        text = f"{value:,.0f}"
        return text.replace(",", ".") if lang == "id" else text
    text = _num(number, lang).removesuffix(",0" if lang == "id" else ".0")
    return f"{text} {unit}"


def format_duration(minutes: float, lang: str = "en") -> str:
    t = _t(lang)
    total = int(round(minutes))
    hours, mins = divmod(total, 60)
    return t["h"].format(h=hours, m=mins) if hours else t["min"].format(m=mins)


def miles_to_km(miles: float) -> float:
    return float(miles) * 1.609344


# ----------------------------------------------------------------------------
# Perbandingan dengan periode sebelumnya
# ----------------------------------------------------------------------------
def previous_period(f: Filters) -> Filters:
    start, end = date.fromisoformat(f.start), date.fromisoformat(f.end)
    days = (end - start).days + 1
    return f._replace(
        start=(start - timedelta(days=days)).isoformat(),
        end=(start - timedelta(days=1)).isoformat(),
    )


def pct_change(current: float, previous: float | None) -> float | None:
    if not previous:
        return None
    return (float(current) - float(previous)) / float(previous) * 100.0


def kpi_deltas(kpi: dict, previous_kpi: dict | None) -> dict:
    keys = ("total_trips", "avg_fare", "avg_distance", "total_revenue")
    if not previous_kpi or not previous_kpi.get("total_trips"):
        return dict.fromkeys(keys)
    return {key: pct_change(kpi[key], previous_kpi[key]) for key in keys}


def delta_label(pct: float | None) -> str | None:
    return None if pct is None else f"{pct:+.1f}%"


def _direction(pct: float, lang: str) -> str:
    t = _t(lang)
    if abs(pct) < 0.05:
        return t["same"]
    key = "higher" if pct > 0 else "lower"
    return t[key].format(pct=_num(abs(pct), lang))


# ----------------------------------------------------------------------------
# Kalimat insight otomatis
# ----------------------------------------------------------------------------
def build_insights(
    f: Filters,
    kpi: dict,
    counts: pl.DataFrame,
    previous_kpi: dict | None = None,
    anomalies: int | None = None,
    top_zone: pl.DataFrame | None = None,
    top_route: pl.DataFrame | None = None,
    lang: str = "en",
) -> list[str]:
    t = _t(lang)
    total = kpi.get("total_trips", 0)
    if not total:
        return [t["empty"]]

    lines: list[str] = []
    days = (date.fromisoformat(f.end) - date.fromisoformat(f.start)).days + 1

    peak = find_peak(counts)
    if peak:
        row = counts.sort("trips", descending=True).row(0, named=True)
        lines.append(
            t["peak"].format(
                when=describe_peak(*peak, lang=lang),
                n=human_number(row["trips"], lang),
                share=_num(row["trips"] / total * 100, lang),
            )
        )
        by_hour = counts.group_by("pickup_hour").agg(pl.col("trips").sum()).sort("trips")
        if by_hour.height > 1:
            quiet = by_hour.row(0, named=True)
            lines.append(
                t["quiet"].format(hour=int(quiet["pickup_hour"]), n=human_number(quiet["trips"], lang))
            )

    if days >= 14 and not counts.is_empty():
        weekend = counts.filter(pl.col("pickup_dow") >= 6)["trips"].sum()
        lines.append(
            t["weekend"].format(
                share=_num(weekend / total * 100, lang), even=_num(200 / 7, lang)
            )
        )

    deltas = kpi_deltas(kpi, previous_kpi)
    if deltas["total_trips"] is not None and deltas["avg_fare"] is not None:
        prev = previous_period(f)
        lines.append(
            t["compare"].format(
                days=days,
                start=prev.start,
                end=prev.end,
                trips=_direction(deltas["total_trips"], lang),
                fare=_direction(deltas["avg_fare"], lang),
            )
        )

    if top_zone is not None and not top_zone.is_empty():
        zone = top_zone.row(0, named=True)
        lines.append(
            t["zone"].format(zone=zone["zone"], share=_num(zone["trips"] / total * 100, lang))
        )
    if top_route is not None and not top_route.is_empty():
        route = top_route.row(0, named=True)
        lines.append(t["route"].format(route=route["route"], n=human_number(route["trips"], lang)))

    if anomalies is not None:
        if anomalies > 0:
            share = anomalies / (total + anomalies) * 100
            lines.append(
                t["anomaly"].format(n=human_number(anomalies, lang), share=_num(share, lang))
            )
        else:
            lines.append(t["anomaly_none"])
    return lines


# ----------------------------------------------------------------------------
# Kualitas data
# ----------------------------------------------------------------------------
def _anomaly_sql() -> str:
    helper = getattr(queries, "_anomaly_condition", None)
    return helper() if helper else f"({queries.ANY_ANOMALY})"


def data_quality_report() -> dict:
    start, end_excl = MIN_DATE, MAX_DATE + timedelta(days=1)
    in_year = (
        f"tpep_pickup_datetime >= TIMESTAMP '{start.isoformat()} 00:00:00' "
        f"AND tpep_pickup_datetime < TIMESTAMP '{end_excl.isoformat()} 00:00:00'"
    )
    row = queries._run(
        f"""SELECT COUNT(*) AS total_rows,
                   COUNT(*) FILTER (WHERE NOT ({in_year})) AS outside_year,
                   COUNT(*) FILTER (WHERE {in_year} AND passenger_count IS NULL) AS missing_passenger,
                   COUNT(*) FILTER (WHERE {in_year} AND RatecodeID IS NULL) AS missing_ratecode,
                   COUNT(*) FILTER (WHERE {in_year} AND ({_anomaly_sql()})) AS anomalies
            FROM trips"""
    ).row(0, named=True)
    year = Filters(MIN_DATE.isoformat(), MAX_DATE.isoformat())
    by_rule = dict(queries.anomaly_summary(year).iter_rows())

    total, outside = int(row["total_rows"]), int(row["outside_year"])
    in_rows = total - outside

    def pct(count: int, base: int) -> float:
        return count / base * 100 if base else 0.0

    return {
        "total_rows": total,
        "outside_year": outside,
        "outside_pct": pct(outside, total),
        "in_year_rows": in_rows,
        "missing_passenger": int(row["missing_passenger"]),
        "missing_ratecode": int(row["missing_ratecode"]),
        "anomalies": int(row["anomalies"]),
        "anomaly_pct": pct(int(row["anomalies"]), in_rows),
        "anomaly_by_rule": by_rule,
    }


def describe_quality(report: dict, lang: str = "en") -> list[str]:
    t = _t(lang)
    lines = [t["q_total"].format(total=f"{report['total_rows']:,}".replace(",", "." if lang == "id" else ","))]
    if report["outside_year"]:
        lines.append(
            t["q_outside"].format(
                n=f"{report['outside_year']:,}", pct=_num(report["outside_pct"], lang, 2)
            )
        )
    else:
        lines.append(t["q_inside"])
    if report["anomalies"]:
        rule, count = max(report["anomaly_by_rule"].items(), key=lambda kv: kv[1])
        lines.append(
            t["q_anomaly"].format(
                n=f"{report['anomalies']:,}",
                pct=_num(report["anomaly_pct"], lang, 2),
                rule=rule,
                count=f"{count:,}",
            )
        )
    else:
        lines.append(t["q_clean"])
    missing = max(report["missing_passenger"], report["missing_ratecode"])
    if missing:
        base = report["in_year_rows"] or 1
        lines.append(t["q_missing"].format(n=f"{missing:,}", pct=_num(missing / base * 100, lang, 2)))
    return lines
