"""
Step 2 - Transform: turn one raw LFB file into a clean table (silver layer).

The LFB has published its data in several files over the years, and they do
not all look the same:
  - some are CSV, some are Excel workbooks split over several sheets;
  - dates are written 01/02/2021 (day first), 02/01/2021 (month first)
    or 01-Jan-09 depending on the file;
  - missing values are written "NULL", left empty, or as text;
  - incident numbers sometimes end with ".00".

This module hides all of that: whatever the file, the output has the same
column names, the same types and real timestamps.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

import numpy as np
import pandas as pd

log = logging.getLogger(__name__)

# Raw column name (lower-case, letters and digits only) -> clean column name.
MOBILISATION_COLUMNS = {
    "incidentnumber": "incident_number",
    "calyear": "cal_year",
    "boroughname": "borough_name",
    "hourofcall": "hour_of_call",
    "resourcemobilisationid": "resource_mobilisation_id",
    "resourcecode": "resource_code",
    "performancereporting": "performance_reporting",
    "dateandtimemobilised": "mobilised_at",
    "dateandtimemobile": "mobile_at",
    "dateandtimearrived": "arrived_at",
    "turnouttimeseconds": "turnout_s",
    "traveltimeseconds": "travel_s",
    "attendancetimeseconds": "attendance_s",
    "deployedfromstationcode": "station_code",
    "deployedfromstationname": "station_name",
    "deployedfromlocation": "deployed_from",
    "pumporder": "pump_order",
    "delaycodeid": "delay_code_id",
    "delaycodedescription": "delay_description",
}

INCIDENT_COLUMNS = {
    "incidentnumber": "incident_number",
    "dateofcall": "date_of_call",
    "timeofcall": "time_of_call",
    "calyear": "cal_year",
    "hourofcall": "hour_of_call",
    "incidentgroup": "incident_group",
    "stopcodedescription": "stop_code",
    "specialservicetype": "special_service_type",
    "propertycategory": "property_category",
    "propertytype": "property_type",
    "postcodedistrict": "postcode_district",
    "incgeoboroughcode": "borough_code",
    "incgeoboroughname": "borough_name",
    "incgeowardcode": "ward_code",
    "incgeowardname": "ward_name",
    "eastingrounded": "easting_rounded",
    "northingrounded": "northing_rounded",
    "latitude": "latitude",
    "longitude": "longitude",
    "incidentstationground": "station_ground",
    "firstpumparrivingattendancetime": "first_pump_s",
    "firstpumparrivingdeployedfromstation": "first_pump_station",
    "secondpumparrivingattendancetime": "second_pump_s",
    "secondpumparrivingdeployedfromstation": "second_pump_station",
    "numstationswithpumpsattending": "num_stations_with_pumps",
    "numpumpsattending": "num_pumps_attending",
    "pumpcount": "pump_count",
    "pumpminutesrounded": "pump_minutes",
    "notionalcost": "notional_cost_gbp",
    "numcalls": "num_calls",
}

MOBILISATION_INTS = ["cal_year", "hour_of_call", "performance_reporting", "turnout_s",
                     "travel_s", "attendance_s", "pump_order", "delay_code_id"]
MOBILISATION_TIMES = ["mobilised_at", "mobile_at", "arrived_at"]
INCIDENT_INTS = ["cal_year", "hour_of_call", "easting_rounded", "northing_rounded",
                 "first_pump_s", "second_pump_s", "num_stations_with_pumps",
                 "num_pumps_attending", "pump_count", "pump_minutes", "num_calls"]
INCIDENT_FLOATS = ["latitude", "longitude", "notional_cost_gbp"]

# Date formats seen in LFB files, tried in this order.
DATE_FORMATS = [
    "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d",
    "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y",
    "%m/%d/%Y %H:%M:%S", "%m/%d/%Y %H:%M", "%m/%d/%Y",
    "%d-%b-%y", "%d-%b-%Y", "%d %b %Y",
]

NULL_STRINGS = {"", "NULL", "NAN", "NONE", "NAT", "N/A", "#N/A"}


def _key(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


# ── Reading ──────────────────────────────────────────────────────────────────

def read_raw(path: Path, mapping: dict) -> pd.DataFrame:
    """Read a CSV or Excel file, keep the useful columns and rename them."""
    wanted = set(mapping)
    if path.suffix.lower() == ".csv":
        frames = []
        for encoding in ("utf-8-sig", "cp1252"):
            try:
                frames = [pd.read_csv(path, dtype=str, encoding=encoding, keep_default_na=False,
                                      usecols=lambda c: _key(c) in wanted)]
                break
            except UnicodeDecodeError:
                continue
    else:
        # Excel files longer than ~1 million rows are split over several sheets.
        sheets = pd.read_excel(path, sheet_name=None, dtype=str, engine="calamine")
        frames = []
        for name, sheet in sheets.items():
            if "incidentnumber" not in {_key(c) for c in sheet.columns}:
                log.info("  sheet %r skipped (no IncidentNumber column)", name)
                continue
            frames.append(sheet[[c for c in sheet.columns if _key(c) in wanted]])
    if not frames:
        raise ValueError(f"No usable table in {path.name}")

    renamed = [f.rename(columns={c: mapping[_key(c)] for c in f.columns}) for f in frames]
    df = pd.concat(renamed, ignore_index=True)
    # Columns that do not exist in this file are added empty, so every
    # silver file has exactly the same columns.
    for col in mapping.values():
        if col not in df.columns:
            df[col] = None
    return df[list(dict.fromkeys(mapping.values()))]


# ── Type conversion helpers ──────────────────────────────────────────────────

def clean_text(s: pd.Series) -> pd.Series:
    s = s.astype("string").str.strip()
    return s.mask(s.str.upper().isin(NULL_STRINGS))


def to_int(s: pd.Series) -> pd.Series:
    return pd.to_numeric(clean_text(s), errors="coerce").round().astype("Int64")


def to_float(s: pd.Series) -> pd.Series:
    return pd.to_numeric(clean_text(s), errors="coerce").astype("Float64")


def parse_datetime(s: pd.Series) -> pd.Series:
    """
    Parse dates written in any of the LFB formats.

    Each format is tried on a sample; the one that reads the most values wins.
    "01/02/2021" could be 1 February or 2 January: in a real file, a day
    greater than 12 appears quickly, so only the right format reads everything.
    """
    text = clean_text(s)
    # Excel times sometimes arrive with microseconds or a trailing ".0".
    text = text.str.replace(r"\.\d+$", "", regex=True)
    sample = text.dropna()
    if sample.empty:
        return pd.Series(pd.NaT, index=s.index, dtype="datetime64[us]")
    sample = sample.sample(min(len(sample), 20_000), random_state=0)
    scores = {fmt: pd.to_datetime(sample, format=fmt, errors="coerce").notna().mean()
              for fmt in DATE_FORMATS}
    best = max(DATE_FORMATS, key=lambda f: scores[f])  # ties: first in the list
    if scores[best] < 0.5:
        log.warning("  no date format fits (best %s = %.0f%%)", best, 100 * scores[best])
    return pd.to_datetime(text, format=best, errors="coerce").astype("datetime64[us]")


def normalise_incident_number(s: pd.Series) -> pd.Series:
    """'235138081.00' -> '235138081'; '000004-01012021' is kept as is."""
    return clean_text(s).str.replace(r"\.0+$", "", regex=True)


def _time_of_day(s: pd.Series) -> pd.Series:
    """
    Time of the call as a duration since midnight. Handles '00:00:37',
    '1900-01-01 00:00:37' and '04:45:57 PM' (12-hour clock, newer files).
    """
    parts = clean_text(s).str.extract(
        r"(?P<h>\d{1,2}):(?P<m>\d{2})(?::(?P<s>\d{2}))?(?:\.\d+)?\s*(?P<ampm>[AaPp][Mm])?\s*$")
    hours = pd.to_numeric(parts["h"], errors="coerce").astype(float).to_numpy()
    minutes = pd.to_numeric(parts["m"], errors="coerce").astype(float).to_numpy()
    secs = pd.to_numeric(parts["s"], errors="coerce").astype(float).fillna(0).to_numpy()
    ampm = parts["ampm"].str.upper().fillna("").to_numpy(dtype=object)
    hours = np.where((ampm == "PM") & (hours < 12), hours + 12, hours)
    hours = np.where((ampm == "AM") & (hours == 12), 0, hours)
    seconds = pd.Series(hours * 3600 + minutes * 60 + secs, index=s.index)
    return pd.to_timedelta(seconds, unit="s")


# ── Clean tables ─────────────────────────────────────────────────────────────

def clean_mobilisations(df: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    out["incident_number"] = normalise_incident_number(df["incident_number"])
    out["resource_mobilisation_id"] = normalise_incident_number(df["resource_mobilisation_id"])
    for col in ("resource_code", "station_code", "station_name", "deployed_from",
                "delay_description"):
        out[col] = clean_text(df[col])
    out["borough_name"] = clean_text(df["borough_name"]).str.upper()
    for col in MOBILISATION_TIMES:
        out[col] = parse_datetime(df[col])
    for col in MOBILISATION_INTS:
        out[col] = to_int(df[col])
    out["cal_year"] = out["cal_year"].fillna(out["mobilised_at"].dt.year.astype("Int64"))
    return out.dropna(subset=["incident_number"]).reset_index(drop=True)


def clean_incidents(df: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    out["incident_number"] = normalise_incident_number(df["incident_number"])
    date = parse_datetime(df["date_of_call"]).dt.normalize()
    out["call_at"] = (date + _time_of_day(df["time_of_call"]).fillna(pd.Timedelta(0))
                      ).astype("datetime64[us]")
    for col in ("incident_group", "stop_code", "special_service_type", "property_category",
                "property_type", "postcode_district", "borough_code", "ward_code",
                "ward_name", "station_ground", "first_pump_station", "second_pump_station"):
        out[col] = clean_text(df[col])
    out["borough_name"] = clean_text(df["borough_name"]).str.upper()
    for col in INCIDENT_INTS:
        out[col] = to_int(df[col])
    for col in INCIDENT_FLOATS:
        out[col] = to_float(df[col])
    out["cal_year"] = out["cal_year"].fillna(out["call_at"].dt.year.astype("Int64"))
    out = fill_coordinates(out)
    return out.dropna(subset=["incident_number"]).reset_index(drop=True)


def fill_coordinates(df: pd.DataFrame) -> pd.DataFrame:
    """
    Latitude/longitude are blank for incidents in homes (privacy). The rounded
    British National Grid position (easting/northing, to the nearest 50 m) is
    always given, so we convert it to GPS coordinates (EPSG:27700 -> 4326).
    """
    missing = (df["latitude"].isna() | (df["latitude"] == 0)) & df["easting_rounded"].notna()
    if not missing.any():
        return df
    from pyproj import Transformer
    to_gps = Transformer.from_crs("EPSG:27700", "EPSG:4326", always_xy=True)
    lon, lat = to_gps.transform(df.loc[missing, "easting_rounded"].astype(float).to_numpy(),
                                df.loc[missing, "northing_rounded"].astype(float).to_numpy())
    df.loc[missing, "latitude"] = np.round(lat, 6)
    df.loc[missing, "longitude"] = np.round(lon, 6)
    return df


def clean_file(path: Path, kind: str) -> pd.DataFrame:
    if kind == "mobilisations":
        return clean_mobilisations(read_raw(path, MOBILISATION_COLUMNS))
    if kind == "incidents":
        return clean_incidents(read_raw(path, INCIDENT_COLUMNS))
    raise ValueError(kind)
