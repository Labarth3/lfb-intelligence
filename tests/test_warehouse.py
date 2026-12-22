"""End to end on a small fake dataset: ingest (mocked download) -> build -> checks -> gold."""

import json

import numpy as np
import pandas as pd
import pytest

from lfb_warehouse import catalogue, config, ingest, quality, warehouse


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    """Point every data folder to a temporary directory."""
    for name in ("RAW_DIR", "SILVER_DIR", "WAREHOUSE_DIR", "GOLD_DIR", "SNAPSHOT_DIR"):
        monkeypatch.setattr(config, name, tmp_path / name.lower())
    monkeypatch.setattr(config, "MANIFEST_PATH", tmp_path / "silver_dir" / "manifest.json")
    monkeypatch.setattr(config, "WEATHER_PARQUET", tmp_path / "silver_dir" / "weather.parquet")
    monkeypatch.setattr(config, "DUCKDB_PATH", tmp_path / "warehouse_dir" / "lfb.duckdb")
    monkeypatch.setattr(config, "QUALITY_REPORT", tmp_path / "data-quality.md")
    return tmp_path


def fake_files(tmp_path, n_per_day=6):
    """Incidents + mobilisations for every day of 2013-2014, in the 2021+ layout."""
    rng = np.random.default_rng(0)
    days = pd.date_range("2013-01-01", "2014-12-31", freq="D")
    calls = days.repeat(n_per_day) + pd.to_timedelta(
        rng.integers(0, 86_400, len(days) * n_per_day), unit="s")
    n = len(calls)
    ids = [f"{i:06d}-{c:%d%m%Y}" for i, c in enumerate(calls)]
    boroughs = ["E09000001", "E09000033", "E09000007"]
    stations = ["Soho", "Westminster", "Euston"]
    attendance = rng.integers(150, 600, n)
    inc = pd.DataFrame({
        "IncidentNumber": ids, "DateOfCall": calls.strftime("%d-%b-%y"),
        "TimeOfCall": calls.strftime("%H:%M:%S"), "HourOfCall": calls.hour,
        "IncidentGroup": rng.choice(["Fire", "False Alarm", "Special Service"], n),
        "StopCodeDescription": "x", "IncGeo_BoroughCode": rng.choice(boroughs, n),
        "IncGeo_BoroughName": "X", "Easting_rounded": 529_000, "Northing_rounded": 181_000,
        "FirstPumpArriving_AttendanceTime": attendance,
    })
    mob = pd.DataFrame({
        "IncidentNumber": ids, "ResourceMobilisationId": range(n),
        "Resource_Code": "A1", "DateAndTimeMobilised": calls.strftime("%d/%m/%Y %H:%M:%S"),
        "TurnoutTimeSeconds": 60, "TravelTimeSeconds": attendance - 60,
        "AttendanceTimeSeconds": attendance, "DeployedFromStation_Code": "A1",
        "DeployedFromStation_Name": rng.choice(stations, n), "PumpOrder": 1,
        "DeployedFromLocation": "Home Station",
    })
    inc_path, mob_path = tmp_path / "inc.csv", tmp_path / "mob.csv"
    inc.to_csv(inc_path, index=False)
    mob.to_csv(mob_path, index=False)
    return inc_path, mob_path


def test_full_run(workspace, monkeypatch):
    inc_path, mob_path = fake_files(workspace)
    resources = {
        "incidents": [catalogue.Resource("i1", "incidents", "Incidents 2013-2014",
                                         "https://x/inc.csv", "csv", "h1", 1, "2013-01", "2014-12")],
        "mobilisations": [catalogue.Resource("m1", "mobilisations", "Mobilisations 2013-2014",
                                             "https://x/mob.csv", "csv", "h2", 1, "2013-01", "2014-12")],
    }
    monkeypatch.setattr(catalogue, "list_resources", lambda kind: resources[kind])
    monkeypatch.setattr(catalogue, "download",
                        lambda res: inc_path if res.kind == "incidents" else mob_path)
    monkeypatch.setattr(ingest.catalogue, "download", catalogue.download)

    assert sorted(ingest.ingest(keep_raw=True)) == ["incidents__i1.parquet", "mobilisations__m1.parquet"]
    # Second run: same hashes, nothing to do (idempotent).
    assert ingest.ingest(keep_raw=True) == []

    counts = warehouse.build()
    assert counts["fact_incident"] == counts["fact_mobilisation"] == 730 * 6
    assert counts["dim_station"] == 3

    con = warehouse.connect(read_only=True)
    closed = dict(con.execute("SELECT station_name, closed_in_2014 FROM dim_station").fetchall())
    assert closed == {"Soho": False, "Westminster": True, "Euston": False}
    con.close()

    checks = {c.name: c for c in quality.run_checks()}
    assert checks["Mobilisations linked to an incident (%)"].value == 100
    assert checks["Call times that disagree with HourOfCall (%)"].value == 0
    assert not checks["Incidents loaded"].passed  # fake data is small, the check must say so

    sizes = warehouse.export_gold()
    assert sizes["monthly_london"] == 24
    monthly = pd.read_csv(config.GOLD_DIR / "monthly_london.csv")
    assert monthly["incidents"].sum() == 730 * 6
    assert set(monthly["reform_period"]) == {"Before 2014 closures", "After 2014 closures"}


def test_changed_hash_is_reprocessed(workspace, monkeypatch):
    inc_path, _ = fake_files(workspace, n_per_day=1)
    res = catalogue.Resource("i1", "incidents", "t", "https://x/inc.csv", "csv", "h1", 1,
                             "2013-01", "2014-12")
    monkeypatch.setattr(catalogue, "list_resources", lambda kind: [res])
    monkeypatch.setattr(catalogue, "download", lambda r: inc_path)
    assert ingest.ingest(kinds=("incidents",), keep_raw=True) == ["incidents__i1.parquet"]
    res.hash = "h1-new"   # the LFB published its monthly update
    assert ingest.ingest(kinds=("incidents",), keep_raw=True) == ["incidents__i1.parquet"]
    manifest = json.loads(config.MANIFEST_PATH.read_text())
    assert manifest["resources"]["i1"]["hash"] == "h1-new"
