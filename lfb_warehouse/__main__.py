"""
Command line for the warehouse.

    python -m lfb_warehouse run        # everything below, in order (what the monthly job does)
    python -m lfb_warehouse ingest     # 1. download + clean the LFB files that changed
    python -m lfb_warehouse weather    # 2. add the missing hours of weather
    python -m lfb_warehouse build      # 3. rebuild the DuckDB star schema
    python -m lfb_warehouse check      # 4. data quality checks + docs/data-quality.md
    python -m lfb_warehouse gold       # 5. export data/gold/*.csv
    python -m lfb_warehouse reports    # incident reports published on the LFB website
    python -m lfb_warehouse snapshot   # live traffic + weather reading (every 30 min job)
    python -m lfb_warehouse pull       # download the latest silver files from GitHub
    python -m lfb_warehouse sql "SELECT ..."   # query the warehouse
"""

from __future__ import annotations

import argparse
import logging
import sys

from . import config


def _pull() -> None:
    """Download the silver Parquet files published by the monthly job."""
    import requests
    api = f"https://api.github.com/repos/Labarth3/lfb-intelligence/releases/tags/{config.RELEASE_TAG}"
    release = requests.get(api, timeout=30)
    release.raise_for_status()
    config.SILVER_DIR.mkdir(parents=True, exist_ok=True)
    for asset in release.json()["assets"]:
        target = config.SILVER_DIR / asset["name"]
        logging.info("Downloading %s (%.0f MB)", asset["name"], asset["size"] / 1e6)
        with requests.get(asset["browser_download_url"], stream=True, timeout=600) as r:
            r.raise_for_status()
            with open(target, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m lfb_warehouse",
                                     description="LFB data warehouse (ingest, build, check).")
    parser.add_argument("command", choices=["run", "ingest", "weather", "build", "check",
                                            "gold", "reports", "snapshot", "pull", "sql"])
    parser.add_argument("query", nargs="?", help="SQL query for the `sql` command")
    parser.add_argument("--force", action="store_true", help="reprocess every file")
    parser.add_argument("--full", action="store_true",
                        help="reports: read the whole archive again")
    parser.add_argument("--keep-raw", action="store_true", help="keep downloaded raw files")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(message)s",
                        datefmt="%H:%M:%S")
    log = logging.getLogger("lfb_warehouse")

    if args.command == "snapshot":
        from .snapshot import take_snapshot
        take_snapshot()
        return 0
    if args.command == "reports":
        from .reports import update_reports
        update_reports(full=args.full)
        return 0
    if args.command == "pull":
        _pull()
        return 0
    if args.command == "sql":
        from .warehouse import connect
        con = connect(read_only=True)
        print(con.execute(args.query or "SHOW TABLES").df().to_string())
        return 0

    from . import ingest, quality, warehouse, weather
    steps = ["ingest", "weather", "build", "check", "gold"] if args.command == "run" \
        else [args.command]
    for step in steps:
        log.info("── %s ──", step)
        if step == "ingest":
            changed = ingest.ingest(force=args.force, keep_raw=args.keep_raw)
            log.info("Files changed: %s", changed or "none")
        elif step == "weather":
            weather.update_weather()
        elif step == "build":
            warehouse.build()
        elif step == "check":
            if not quality.check_and_report():
                log.error("Blocking data quality errors: see docs/data-quality.md")
                return 1
        elif step == "gold":
            warehouse.export_gold()
    return 0


if __name__ == "__main__":
    sys.exit(main())
