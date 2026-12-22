"""
Incremental ingestion: only process the files that changed.

manifest.json remembers, for every published file, the hash we last
processed. On each run we compare it with the hash announced by the
London Datastore:
  - same hash      -> nothing to do (old files never change);
  - new/new hash   -> download, clean, write the Parquet file again.

The first run therefore loads the whole history since 2009 (a backfill),
and later runs only reload the file of the current period, once a month
when the LFB publishes its update. Running it twice in a row is harmless
(the job is idempotent).
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from . import catalogue, clean, config

log = logging.getLogger(__name__)


def load_manifest() -> dict:
    if config.MANIFEST_PATH.exists():
        return json.loads(config.MANIFEST_PATH.read_text())
    return {"resources": {}}


def save_manifest(manifest: dict) -> None:
    config.SILVER_DIR.mkdir(parents=True, exist_ok=True)
    config.MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")


def ingest(kinds=("incidents", "mobilisations"), force: bool = False,
           keep_raw: bool = False) -> list[str]:
    """Bring data/silver up to date. Returns the Parquet files that changed."""
    manifest = load_manifest()
    known = manifest["resources"]
    changed = []

    for kind in kinds:
        resources = catalogue.list_resources(kind)
        log.info("%s: %d published files", kind, len(resources))
        for res in resources:
            entry = known.get(res.id, {})
            parquet = config.SILVER_DIR / res.silver_name
            if not force and entry.get("hash") == res.hash and parquet.exists():
                log.info("  unchanged: %s", res.title)
                continue

            log.info("  NEW or UPDATED: %s (covers %s to %s)",
                     res.title, res.coverage_from, res.coverage_to)
            raw_path = catalogue.download(res)
            df = clean.clean_file(raw_path, kind)
            config.SILVER_DIR.mkdir(parents=True, exist_ok=True)
            df.to_parquet(parquet, index=False, compression="zstd")
            log.info("  -> %s: %s rows", parquet.name, f"{len(df):,}")

            known[res.id] = {
                "kind": kind, "title": res.title, "file": res.silver_name,
                "hash": res.hash, "rows": int(len(df)),
                "coverage_from": res.coverage_from, "coverage_to": res.coverage_to,
                "source_url": res.url,
                "processed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
            save_manifest(manifest)
            changed.append(res.silver_name)
            if not keep_raw:
                # The raw file can be downloaded again at any time: free the disk.
                raw_path.unlink(missing_ok=True)
                raw_path.with_name(raw_path.name + ".hash").unlink(missing_ok=True)

        # A file removed from the Datastore must not stay in the warehouse.
        current = {r.id for r in resources}
        for rid in [rid for rid, e in known.items() if e["kind"] == kind and rid not in current]:
            log.warning("  file no longer published, removed: %s", known[rid]["title"])
            (config.SILVER_DIR / known[rid]["file"]).unlink(missing_ok=True)
            del known[rid]
            changed.append("removed:" + rid)

    manifest["last_check"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    save_manifest(manifest)
    return changed
