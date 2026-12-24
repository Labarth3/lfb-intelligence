"""
Incident reports published by the London Fire Brigade on its website.

The open data says *how many* incidents happen and how fast engines arrive,
but not *what* happened. For that, the LFB publishes a short news page for
its notable incidents (house fires, warehouse fires, rescues, floods...) at
https://www.london-fire.gov.uk/incidents/, with the borough, the type and a
one-line summary such as "Six fire engines and around 40 firefighters were
called to...". About 700 a year since 2021.

This module reads the list pages (10 reports per page, newest first) and
keeps one row per report in data/gold/incident_reports.csv:

    published_date, published_time, borough, borough_code, incident_type,
    title, summary, fire_engines, firefighters, url

Only the public list pages are read, politely (one page at a time, with a
pause). The first run reads the whole archive (~450 pages, ~5 minutes);
later runs stop as soon as a page only holds reports already known.
"""

from __future__ import annotations

import csv
import logging
import re
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup

from . import config

log = logging.getLogger(__name__)
LONDON = ZoneInfo("Europe/London")

LIST_URL = "https://www.london-fire.gov.uk/incidents/"
REPORTS_CSV = config.GOLD_DIR / "incident_reports.csv"
FIELDS = ["published_date", "published_time", "borough", "borough_code", "incident_type",
          "title", "summary", "fire_engines", "firefighters", "url"]
PAUSE_S = 0.5
MAX_PAGES = 1000

# The website writes a few borough names differently from the open data.
BOROUGH_ALIASES = {"The City of London": "City of London"}

NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
    "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19, "twenty": 20, "twenty-five": 25, "thirty": 30, "thirty-five": 35,
    "forty": 40, "forty-five": 45, "fifty": 50, "sixty": 60, "seventy": 70,
    "eighty": 80, "ninety": 90, "hundred": 100, "a hundred": 100, "one hundred": 100,
}
_NUMBER = r"(\d+|a hundred|one hundred|[a-z]+(?:-[a-z]+)?)"
ENGINES_RE = re.compile(_NUMBER + r"\s+fire engines?\b", re.I)
FIREFIGHTERS_RE = re.compile(_NUMBER + r"\s+firefighters\b", re.I)


def _to_int(word: str) -> int | None:
    word = word.lower()
    if word.isdigit():
        return int(word)
    return NUMBER_WORDS.get(word)


def count_in(pattern: re.Pattern, text: str) -> int | None:
    """'Six fire engines and around 40 firefighters' -> 6 (engines) or 40 (firefighters)."""
    match = pattern.search(text or "")
    return _to_int(match.group(1)) if match else None


def parse_date(value: str, today: date | None = None) -> str:
    """'21/12/2026' -> '2026-12-21'. The newest items may say 'Today' or 'Yesterday'."""
    today = today or datetime.now(LONDON).date()
    words = {"today": today, "yesterday": today - timedelta(days=1)}
    if value.strip().lower() in words:
        return words[value.strip().lower()].isoformat()
    try:
        return datetime.strptime(value.strip(), "%d/%m/%Y").date().isoformat()
    except ValueError:
        return value.strip()


def parse_time(value: str) -> str:
    """'9:17 PM' -> '21:17' (so that reports sort correctly)."""
    try:
        return datetime.strptime(value.strip(), "%I:%M %p").strftime("%H:%M")
    except ValueError:
        return value.strip()


def borough_codes() -> dict[str, str]:
    with open(config.REFERENCE_DIR / "census_2021_boroughs.csv", encoding="utf-8") as f:
        return {row["borough"]: row["code"] for row in csv.DictReader(f)}


def parse_page(html: str, codes: dict[str, str]) -> list[dict]:
    """Turn one list page into report rows."""
    soup = BeautifulSoup(html, "html.parser")
    rows = []
    for card in soup.select(".article-card"):
        link = card.select_one(".article-card__title a")
        if link is None:
            continue

        def text(selector: str) -> str:
            node = card.select_one(selector)
            return node.get_text(" ", strip=True) if node else ""

        borough = BOROUGH_ALIASES.get(text(".article-card__loc"), text(".article-card__loc"))
        summary = text(".article-card__desc")
        date = parse_date(text(".article-card__date"))
        clock = parse_time(text(".article-card__time"))
        rows.append({
            "published_date": date,
            "published_time": clock,
            "borough": borough,
            "borough_code": codes.get(borough, ""),
            "incident_type": text(".article-card__type"),
            "title": link.get_text(" ", strip=True),
            "summary": summary,
            "fire_engines": count_in(ENGINES_RE, summary),
            "firefighters": count_in(FIREFIGHTERS_RE, summary),
            "url": link.get("href", "").strip(),
        })
    return rows


def _read_existing(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def update_reports(full: bool = False, path: Path = REPORTS_CSV) -> int:
    """Add the reports published since the last run. Returns the number of new reports."""
    existing = [] if full else _read_existing(path)
    known = {row["url"] for row in existing}
    codes = borough_codes()
    session = requests.Session()
    session.headers.update(config.HTTP_HEADERS)

    new_rows: list[dict] = []
    for page in range(1, MAX_PAGES + 1):
        r = session.get(LIST_URL, params={"page": page}, timeout=30)
        r.raise_for_status()
        rows = parse_page(r.text, codes)
        if not rows:
            break                       # past the last page
        fresh = [row for row in rows if row["url"] not in known]
        new_rows.extend(fresh)
        known.update(row["url"] for row in fresh)
        if not fresh and not full:
            break                       # everything older is already saved
        time.sleep(PAUSE_S)
    log.info("Incident reports: %d new, %d in total", len(new_rows), len(new_rows) + len(existing))

    if not new_rows and existing:
        return 0
    # Newest first, as on the website.
    all_rows = new_rows + existing
    all_rows.sort(key=lambda row: (row["published_date"], row["published_time"]), reverse=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(all_rows)
    return len(new_rows)
