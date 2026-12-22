"""
Settings shared by every step of the warehouse.

Folder layout (all under data/, only gold/ and reference/ are committed):

    data/raw/        bronze  - files exactly as published by the LFB (re-downloadable, never committed)
    data/silver/     silver  - one clean Parquet file per published file + manifest.json
    data/warehouse/  the DuckDB database built from silver (star schema)
    data/gold/       small CSV tables ready for analysis (committed to the repository)
    data/reference/  hand-made lookup tables (fire stations, Census 2021)
    data/snapshots/  live TfL traffic and weather readings (kept on the `snapshots` branch)
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RAW_DIR = DATA / "raw"
SILVER_DIR = DATA / "silver"
WAREHOUSE_DIR = DATA / "warehouse"
GOLD_DIR = DATA / "gold"
REFERENCE_DIR = DATA / "reference"
SNAPSHOT_DIR = DATA / "snapshots"
QUALITY_REPORT = ROOT / "docs" / "data-quality.md"

DUCKDB_PATH = WAREHOUSE_DIR / "lfb.duckdb"
MANIFEST_PATH = SILVER_DIR / "manifest.json"
WEATHER_PARQUET = SILVER_DIR / "weather_hourly.parquet"

# London Datastore (API v2). Each dataset is a list of files ("resources").
DATASTORE_API = "https://data.london.gov.uk/api/v2/dataset/{slug}"
DATASETS = {
    "mobilisations": "london-fire-brigade-mobilisation-records",
    "incidents": "london-fire-brigade-incident-records",
}

# GitHub release that stores the silver Parquet files between two runs.
RELEASE_TAG = "warehouse-data"

# Open-Meteo: free weather API, no key needed (data under CC BY 4.0).
LONDON_LAT, LONDON_LON = 51.5072, -0.1276
OPEN_METEO_ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
OPEN_METEO_FORECAST = "https://api.open-meteo.com/v1/forecast"
WEATHER_START = "2009-01-01"
WEATHER_VARIABLES = ["temperature_2m", "precipitation", "rain", "snowfall",
                     "wind_speed_10m", "weather_code"]

# TfL Unified API: status of London's main roads.
TFL_ROAD_STATUS = "https://api.tfl.gov.uk/Road/all/Status"

# LFB target: the first fire engine should arrive within 6 minutes.
TARGET_SECONDS = 6 * 60

# Date of the 2014 station closures (10 stations closed on 9 January 2014).
REFORM_DATE = "2014-01-09"

HTTP_HEADERS = {"User-Agent": "lfb-intelligence-warehouse/1.0 (open-data portfolio project)"}
