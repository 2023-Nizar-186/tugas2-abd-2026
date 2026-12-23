"""Referensi nama zona taksi TLC untuk membuat hasil query mudah dipahami."""

from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path

from src.utils import PROJECT_ROOT

ZONE_LOOKUP_PATH = PROJECT_ROOT / "data" / "taxi_zone_lookup.csv"
ZONE_GEOJSON_PATH = PROJECT_ROOT / "data" / "taxi_zones.geojson"


@lru_cache(maxsize=1)
def load_zones() -> dict[int, dict[str, str]]:
    """Muat lookup TLC sekali dan kembalikan data berdasarkan LocationID."""
    if not ZONE_LOOKUP_PATH.is_file():
        return {}
    with ZONE_LOOKUP_PATH.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = csv.DictReader(handle)
        return {
            int(row["LocationID"]): {
                "borough": row["Borough"].strip(),
                "zone_name": row["Zone"].strip(),
                "service_zone": row["service_zone"].strip(),
            }
            for row in rows
            if row.get("LocationID", "").strip().isdigit()
        }


def zone_record(zone_id: int | None) -> dict[str, object]:
    """Kembalikan label zona dengan fallback aman untuk ID yang tidak dikenal."""
    if zone_id is None:
        return {
            "zone_id": None,
            "zone_name": "Unknown zone",
            "borough": "Unknown",
            "service_zone": "Unknown",
            "zone_label": "Unknown zone",
        }
    record = load_zones().get(int(zone_id))
    if record is None:
        return {
            "zone_id": int(zone_id),
            "zone_name": f"Zone {int(zone_id)}",
            "borough": "Unknown",
            "service_zone": "Unknown",
            "zone_label": f"Zone {int(zone_id)}",
        }
    return {
        "zone_id": int(zone_id),
        **record,
        "zone_label": f"{record['zone_name']} ({record['borough']})",
    }


def zone_label(zone_id: int | None) -> str:
    return str(zone_record(zone_id)["zone_label"])

