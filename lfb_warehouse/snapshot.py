"""
Near-real-time collection: road traffic (TfL) and current weather.

The LFB only publishes its data once a month, but traffic and weather
change every minute and nobody keeps their history for us. So a GitHub
Actions job calls this every 30 minutes and appends one reading to
monthly CSV files:

    data/snapshots/tfl_roads/YYYY-MM.csv     one row per main road per reading
    data/snapshots/weather_now/YYYY-MM.csv   one row per reading

These files live on the `snapshots` branch (so the main branch history is
not filled with automatic commits) and are joined to the incidents once
the LFB publishes the matching month.
"""

from __future__ import annotations

import csv
import logging
import os
from datetime import datetime, timezone
from pathlib import Path

import requests

from . import config

log = logging.getLogger(__name__)

ROAD_FIELDS = ["reading_at_utc", "road_id", "road_name", "status_severity",
               "status_description"]
WEATHER_FIELDS = ["reading_at_utc"] + config.WEATHER_VARIABLES


def _append(path: Path, fields: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    new_file = not path.exists()
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        if new_file:
            writer.writeheader()
        writer.writerows(rows)


def read_roads(now: str) -> list[dict]:
    params = {}
    if os.getenv("TFL_APP_KEY"):
        params["app_key"] = os.getenv("TFL_APP_KEY")
    r = requests.get(config.TFL_ROAD_STATUS, params=params,
                     headers=config.HTTP_HEADERS, timeout=30)
    r.raise_for_status()
    return [{
        "reading_at_utc": now,
        "road_id": road.get("id"),
        "road_name": road.get("displayName"),
        "status_severity": road.get("statusSeverity"),
        "status_description": road.get("statusSeverityDescription"),
    } for road in r.json()]


def read_weather(now: str) -> dict:
    params = {"latitude": config.LONDON_LAT, "longitude": config.LONDON_LON,
              "current": ",".join(config.WEATHER_VARIABLES), "timezone": "UTC"}
    r = requests.get(config.OPEN_METEO_FORECAST, params=params,
                     headers=config.HTTP_HEADERS, timeout=30)
    r.raise_for_status()
    current = r.json()["current"]
    return {"reading_at_utc": now, **{v: current.get(v) for v in config.WEATHER_VARIABLES}}


def take_snapshot(out_dir: Path = config.SNAPSHOT_DIR) -> dict:
    """Take one reading of each source. One failing source does not stop the other."""
    now_dt = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    now, month = now_dt.strftime("%Y-%m-%dT%H:%M:%SZ"), now_dt.strftime("%Y-%m")
    result = {}
    try:
        roads = read_roads(now)
        _append(out_dir / "tfl_roads" / f"{month}.csv", ROAD_FIELDS, roads)
        result["roads"] = len(roads)
    except (requests.RequestException, ValueError) as e:
        log.error("TfL reading failed: %s", e)
    try:
        _append(out_dir / "weather_now" / f"{month}.csv", WEATHER_FIELDS, [read_weather(now)])
        result["weather"] = 1
    except (requests.RequestException, ValueError, KeyError) as e:
        log.error("Weather reading failed: %s", e)
    if not result:
        raise RuntimeError("Both live sources failed")
    log.info("Snapshot %s: %s", now, result)
    return result
