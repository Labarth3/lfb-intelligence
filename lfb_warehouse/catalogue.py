"""
Step 1 - Extract: find and download the files published by the LFB.

The London Datastore does not offer row-level queries. Each dataset is a
list of files (CSV or Excel), each covering a period (for example
"Incident data from 2009 - 2017"). The most recent file is replaced every
month. Every file comes with a hash: if the hash has not changed since the
last run, the file has not changed and there is nothing to do.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote

import requests

from . import config

log = logging.getLogger(__name__)


@dataclass
class Resource:
    """One file of a London Datastore dataset."""

    id: str
    kind: str            # "mobilisations" or "incidents"
    title: str
    url: str
    format: str          # "csv" or "xlsx"
    hash: str
    size: int
    coverage_from: str
    coverage_to: str

    @property
    def filename(self) -> str:
        return unquote(self.url.rsplit("/", 1)[-1].split("?")[0])

    @property
    def silver_name(self) -> str:
        """Name of the clean Parquet file, stable across monthly updates."""
        return f"{self.kind}__{self.id}.parquet"


def _get_json(url: str, retries: int = 4) -> dict:
    for attempt in range(1, retries + 1):
        try:
            r = requests.get(url, headers=config.HTTP_HEADERS, timeout=60)
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            if attempt == retries:
                raise
            log.warning("Request failed (%s), retrying in %ss", e, 5 * attempt)
            time.sleep(5 * attempt)
    raise RuntimeError("unreachable")


def list_resources(kind: str) -> list[Resource]:
    """Every data file (not the metadata sheet) of the dataset, oldest first."""
    meta = _get_json(config.DATASTORE_API.format(slug=config.DATASETS[kind]))
    resources = []
    for rid, r in (meta.get("resources") or {}).items():
        url = r.get("url", "")
        ext = url.lower().split("?")[0].rsplit(".", 1)[-1]
        # Files without a time coverage are documentation (column definitions).
        if ext not in ("csv", "xlsx") or not r.get("temporal_coverage_from"):
            continue
        resources.append(Resource(
            id=rid, kind=kind, title=r.get("title", "").strip(), url=url, format=ext,
            hash=r.get("check_hash", ""), size=int(r.get("check_size") or 0),
            coverage_from=r.get("temporal_coverage_from", ""),
            coverage_to=r.get("temporal_coverage_to", ""),
        ))
    return sorted(resources, key=lambda r: r.coverage_from)


def download(resource: Resource, target_dir: Path = config.RAW_DIR) -> Path:
    """Download a file into data/raw (bronze layer), streaming it to disk."""
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / resource.filename
    hash_file = target.with_name(target.name + ".hash")
    if target.exists() and hash_file.exists() and hash_file.read_text() == resource.hash:
        log.info("Already downloaded: %s", resource.filename)
        return target

    log.info("Downloading %s (%.0f MB)", resource.filename, resource.size / 1e6)
    tmp = target.with_name(target.name + ".part")
    for attempt in range(1, 4):
        try:
            with requests.get(resource.url, headers=config.HTTP_HEADERS,
                              stream=True, timeout=600) as r:
                r.raise_for_status()
                with open(tmp, "wb") as f:
                    for chunk in r.iter_content(chunk_size=1 << 20):
                        f.write(chunk)
            break
        except requests.RequestException as e:
            tmp.unlink(missing_ok=True)
            if attempt == 3:
                raise
            log.warning("Download failed (%s), retrying", e)
            time.sleep(10 * attempt)
    tmp.replace(target)
    hash_file.write_text(resource.hash)
    return target
