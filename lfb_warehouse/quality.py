"""
Step 4 - Data quality checks.

Every run checks the warehouse before publishing anything. Two levels:
  - ERROR:   the data is not usable (empty table, broken join...). The
             job stops and GitHub opens an issue; nothing is published.
  - WARNING: something looks odd and is reported in docs/data-quality.md,
             but the data can still be used (for example a few negative
             travel times, which exist in the raw LFB data).
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass
from datetime import datetime, timezone

from . import config, ingest, warehouse

log = logging.getLogger(__name__)


@dataclass
class Check:
    name: str
    level: str          # "error" or "warning"
    value: float
    limit: str
    passed: bool
    explanation: str


def _scalar(con, sql: str) -> float:
    value = con.execute(sql).fetchone()[0]
    return float(value) if value is not None else 0.0


def run_checks() -> list[Check]:
    con = warehouse.connect(read_only=True)
    checks: list[Check] = []

    def add(name, level, sql, ok, limit, explanation):
        value = _scalar(con, sql)
        checks.append(Check(name, level, round(value, 3), limit, bool(ok(value)), explanation))

    add("Incidents loaded", "error", "SELECT count(*) FROM fact_incident",
        lambda v: v >= 100_000, ">= 100,000", "The incident table must not be (almost) empty.")
    add("Mobilisations loaded", "error", "SELECT count(*) FROM fact_mobilisation",
        lambda v: v >= 100_000, ">= 100,000", "The mobilisation table must not be (almost) empty.")
    add("Mobilisations linked to an incident (%)", "error",
        """SELECT 100.0 * avg(CAST(i.incident_number IS NOT NULL AS INTEGER))
           FROM fact_mobilisation m LEFT JOIN fact_incident i USING (incident_number)""",
        lambda v: v >= 90, ">= 90%",
        "Each fire engine sent should match an incident. A drop means the incident "
        "numbers are written differently in a new file.")
    add("Incidents with a known borough (%)", "error",
        """SELECT 100.0 * avg(CAST(b.borough_code IS NOT NULL AS INTEGER))
           FROM fact_incident f LEFT JOIN dim_borough b USING (borough_code)""",
        lambda v: v >= 99, ">= 99%", "Borough codes must match the 33 London boroughs.")
    add("Months missing since 2009", "error",
        """WITH months AS (SELECT DISTINCT d.year_month FROM fact_incident JOIN dim_date d USING (date_key))
           SELECT count(*) FROM (SELECT DISTINCT year_month FROM dim_date
                                 WHERE date <= (SELECT max(call_at) FROM fact_incident)) all_m
           WHERE year_month NOT IN (SELECT year_month FROM months)""",
        lambda v: v == 0, "0", "Every month between January 2009 and the latest data must have incidents.")
    add("Call times that disagree with HourOfCall (%)", "error",
        """SELECT 100.0 * avg(CAST(hour(call_at) <> hour_of_call AS INTEGER))
           FROM fact_incident WHERE hour_of_call IS NOT NULL""",
        lambda v: v <= 1, "<= 1%",
        "The time of call is rebuilt from two columns; it must match the hour the LFB gives.")
    add("Incidents dated in the future", "error",
        "SELECT count(*) FROM fact_incident WHERE call_at > localtimestamp",
        lambda v: v == 0, "0", "A date after today means a date format was misread.")
    add("Mobilisations without a station", "warning",
        "SELECT 100.0 * avg(CAST(station_key IS NULL AS INTEGER)) FROM fact_mobilisation",
        lambda v: v <= 1, "<= 1%", "Fire engines whose home station is unknown.")
    add("Stations not in the reference list", "warning",
        "SELECT count(*) FROM dim_station WHERE status = 'not in station list'",
        lambda v: v <= 30, "<= 30",
        "Engines lent by neighbouring fire services (Surrey, Kent, Essex, Hertfordshire...). "
        "A sudden jump would mean station names were spelled differently in a new file.")
    add("Negative or zero attendance times", "warning",
        "SELECT count(*) FROM fact_mobilisation WHERE attendance_s <= 0",
        lambda v: v <= 1_000, "<= 1,000", "Clock errors in the raw data; excluded from averages by analysts.")
    add("Attendance times over 2 hours", "warning",
        "SELECT count(*) FROM fact_mobilisation WHERE attendance_s > 7200",
        lambda v: v <= 1_000, "<= 1,000", "Probably engines that were reassigned while travelling.")
    add("Incidents without first pump time (%)", "warning",
        "SELECT 100.0 * avg(CAST(first_pump_s IS NULL AS INTEGER)) FROM fact_incident",
        lambda v: v <= 10, "<= 10%",
        "Incidents where no engine arrived (cancelled on the way, or handled by phone).")
    add("Hours of weather missing (%)", "warning",
        """SELECT 100.0 * avg(CAST(w.hour IS NULL AS INTEGER))
           FROM fact_incident f LEFT JOIN dim_weather_hour w ON w.hour = f.weather_hour
           WHERE f.call_at < localtimestamp - INTERVAL 7 DAY""",
        lambda v: v <= 1, "<= 1%", "Incidents that could not be matched to the weather of that hour.")
    con.close()
    return checks


def write_report(checks: list[Check]) -> None:
    manifest = ingest.load_manifest()
    con = warehouse.connect(read_only=True)
    first, last = con.execute("SELECT min(call_at), max(call_at) FROM fact_incident").fetchone()
    con.close()
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    status = "✅ all checks passed" if all(c.passed for c in checks) else (
        "❌ blocking errors" if any(not c.passed and c.level == "error" for c in checks)
        else "⚠️ warnings only")

    lines = [
        "# Data quality report", "",
        f"_Generated automatically on {now} by the warehouse job._", "",
        f"**Status: {status}** · data from {first:%d %B %Y} to {last:%d %B %Y}", "",
        "| Check | Level | Value | Expected | Result |",
        "|---|---|---:|---|---|",
    ]
    for c in checks:
        mark = "✅" if c.passed else ("❌" if c.level == "error" else "⚠️")
        value = f"{c.value:,.2f}".rstrip("0").rstrip(".")
        lines.append(f"| {c.name} | {c.level} | {value} | {c.limit} | {mark} |")
    lines += ["", "**What each check means**", ""]
    lines += [f"- **{c.name}**: {c.explanation}" for c in checks]
    lines += ["", "## Source files", "",
              "| File published by the LFB | Covers | Clean rows |", "|---|---|---:|"]
    for e in sorted(manifest["resources"].values(), key=lambda e: (e["kind"], e["coverage_from"])):
        lines.append(f"| {e['title']} | {e['coverage_from']} → {e['coverage_to']} | {e['rows']:,} |")
    config.QUALITY_REPORT.parent.mkdir(parents=True, exist_ok=True)
    config.QUALITY_REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (config.GOLD_DIR / "quality_checks.json").write_text(
        json.dumps([asdict(c) for c in checks], indent=2) + "\n")


def check_and_report() -> bool:
    """Run the checks, write the report, return True if no blocking error."""
    checks = run_checks()
    config.GOLD_DIR.mkdir(parents=True, exist_ok=True)
    write_report(checks)
    for c in checks:
        log.log(logging.INFO if c.passed else logging.WARNING,
                "  [%s] %-42s %s (expected %s)", "ok" if c.passed else c.level.upper(),
                c.name, c.value, c.limit)
    return not any(not c.passed and c.level == "error" for c in checks)
