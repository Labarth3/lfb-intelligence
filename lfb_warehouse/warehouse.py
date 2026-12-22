"""
Step 3 - Load: build the DuckDB warehouse and export the gold tables.

DuckDB is a database that lives in a single file, with no server to run.
It reads the Parquet files directly, so rebuilding the whole star schema
from 2009 takes seconds. You can open the result yourself:

    python -m lfb_warehouse sql "SELECT * FROM fact_incident LIMIT 5"
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

import duckdb

from . import config

log = logging.getLogger(__name__)
SQL_DIR = Path(__file__).parent / "sql"

EMPTY_WEATHER = ("(SELECT CAST(NULL AS TIMESTAMP) AS hour, "
                 + ", ".join(f"CAST(NULL AS DOUBLE) AS {v}" for v in config.WEATHER_VARIABLES)
                 + " WHERE false)")


def _fill(sql: str) -> str:
    weather = (f"read_parquet('{config.WEATHER_PARQUET.as_posix()}')"
               if config.WEATHER_PARQUET.exists() else EMPTY_WEATHER)
    return (sql.replace("{silver}", config.SILVER_DIR.as_posix())
               .replace("{reference}", config.REFERENCE_DIR.as_posix())
               .replace("{reform_date}", config.REFORM_DATE)
               .replace("{target_s}", str(config.TARGET_SECONDS))
               .replace("{weather_source}", weather))


def connect(read_only: bool = False) -> duckdb.DuckDBPyConnection:
    config.WAREHOUSE_DIR.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(config.DUCKDB_PATH), read_only=read_only)


def build() -> dict:
    """(Re)build every table of the star schema. Returns row counts."""
    if not list(config.SILVER_DIR.glob("incidents__*.parquet")) or \
       not list(config.SILVER_DIR.glob("mobilisations__*.parquet")):
        raise FileNotFoundError("No silver files: run `python -m lfb_warehouse ingest` first")
    con = connect()
    con.execute(_fill((SQL_DIR / "warehouse.sql").read_text()))
    _build_traffic(con)
    counts = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
              for t in list_tables(con)}
    con.close()
    for table, n in counts.items():
        log.info("  %-22s %12s rows", table, f"{n:,}")
    return counts


def _build_traffic(con) -> None:
    """Road status readings taken every 30 minutes (see snapshot.py), if any."""
    files = sorted((config.SNAPSHOT_DIR / "tfl_roads").glob("*.csv"))
    if not files:
        con.execute("""CREATE OR REPLACE TABLE fact_road_status (
            reading_at_utc TIMESTAMP, road_id VARCHAR, road_name VARCHAR,
            status_severity VARCHAR, status_description VARCHAR)""")
        return
    paths = ", ".join(f"'{p.as_posix()}'" for p in files)
    con.execute(f"""
        CREATE OR REPLACE TABLE fact_road_status AS
        SELECT CAST(reading_at_utc AS TIMESTAMP) AS reading_at_utc, road_id, road_name,
               status_severity, status_description
        FROM read_csv([{paths}], header = true, union_by_name = true, all_varchar = true)""")


def list_tables(con) -> list[str]:
    return [r[0] for r in con.execute(
        "SELECT table_name FROM information_schema.tables ORDER BY table_name").fetchall()]


def gold_queries() -> dict[str, str]:
    text = _fill((SQL_DIR / "gold.sql").read_text())
    blocks = re.split(r"^-- name: (\w+)\s*$", text, flags=re.M)
    queries = {name: sql.strip().rstrip(";") for name, sql in zip(blocks[1::2], blocks[2::2])}
    queries["daily_road_status"] = """
        SELECT CAST(timezone('Europe/London', timezone('UTC', reading_at_utc)) AS DATE) AS date,
               count(DISTINCT reading_at_utc)                         AS readings,
               count(DISTINCT road_id)                                AS roads,
               round(100 * avg(CAST(status_severity <> 'Good' AS INTEGER)), 2) AS pct_road_readings_disrupted,
               round(100 * avg(CAST(status_severity IN ('Serious', 'Severe', 'Closure') AS INTEGER)), 2)
                                                                      AS pct_road_readings_serious
        FROM fact_road_status
        GROUP BY 1 ORDER BY 1"""
    return queries


def export_gold() -> dict[str, int]:
    config.GOLD_DIR.mkdir(parents=True, exist_ok=True)
    con = connect(read_only=True)
    sizes = {}
    for name, sql in gold_queries().items():
        df = con.execute(sql).df()
        df.to_csv(config.GOLD_DIR / f"{name}.csv", index=False)
        sizes[name] = len(df)
        log.info("  gold/%-30s %8s rows", name + ".csv", f"{len(df):,}")
    con.close()
    return sizes
