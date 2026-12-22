"""
Hourly weather in central London since 2009 (Open-Meteo historical API).

No API key is needed. The archive is complete up to about five days ago,
so each run only asks for the days that are missing (plus a small overlap
in case recent values were corrected).

Source: Open-Meteo.com, data under CC BY 4.0.
"""

from __future__ import annotations

import logging
import time
from datetime import date, timedelta

import pandas as pd
import requests

from . import config

log = logging.getLogger(__name__)


def _fetch(start: date, end: date) -> pd.DataFrame:
    params = {
        "latitude": config.LONDON_LAT, "longitude": config.LONDON_LON,
        "start_date": start.isoformat(), "end_date": end.isoformat(),
        "hourly": ",".join(config.WEATHER_VARIABLES), "timezone": "Europe/London",
    }
    for attempt in range(1, 5):
        try:
            r = requests.get(config.OPEN_METEO_ARCHIVE, params=params,
                             headers=config.HTTP_HEADERS, timeout=120)
            r.raise_for_status()
            hourly = r.json()["hourly"]
            break
        except (requests.RequestException, KeyError) as e:
            if attempt == 4:
                raise
            log.warning("Open-Meteo request failed (%s), retrying", e)
            time.sleep(15 * attempt)
    df = pd.DataFrame(hourly)
    # Local London time, like the LFB timestamps.
    df["time"] = pd.to_datetime(df["time"]).astype("datetime64[us]")
    return df.rename(columns={"time": "hour"})


def update_weather(today: date | None = None) -> int:
    """Append the missing days to data/silver/weather_hourly.parquet. Returns rows added."""
    today = today or date.today()
    end = today - timedelta(days=6)
    existing = None
    start = date.fromisoformat(config.WEATHER_START)
    if config.WEATHER_PARQUET.exists():
        existing = pd.read_parquet(config.WEATHER_PARQUET)
        if not existing.empty:
            start = existing["hour"].max().date() - timedelta(days=7)
    if start > end:
        log.info("Weather already up to date")
        return 0

    chunks = []
    chunk_start = start
    while chunk_start <= end:  # one request per year keeps answers small
        chunk_end = min(date(chunk_start.year, 12, 31), end)
        log.info("Weather %s -> %s", chunk_start, chunk_end)
        chunks.append(_fetch(chunk_start, chunk_end))
        chunk_start = chunk_end + timedelta(days=1)

    new = pd.concat(chunks, ignore_index=True)
    combined = new if existing is None else pd.concat([existing, new], ignore_index=True)
    combined = (combined.drop_duplicates(subset="hour", keep="last")
                .sort_values("hour").reset_index(drop=True))
    config.SILVER_DIR.mkdir(parents=True, exist_ok=True)
    combined.to_parquet(config.WEATHER_PARQUET, index=False, compression="zstd")
    added = len(combined) - (0 if existing is None else len(existing))
    log.info("Weather: %s hours in total (%+d)", f"{len(combined):,}", added)
    return added
