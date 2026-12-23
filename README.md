# Do London's firefighters arrive in time?

![Project banner](docs/img/banner.png)

**In short:** I analysed 15 years of London Fire Brigade (LFB) call-outs to understand why fire engines sometimes take more than 6 minutes to arrive, and what could be done about it. I then automated the follow-up: a program fetches the latest public data several times a day and recalculates the indicators, and a small **data warehouse** reloads the full history since 2009 every month, checks its quality and records live traffic and weather every 30 minutes.

| I want to… | Go to |
| --- | --- |
| Read the findings, no technical background needed | [Interactive report](https://labarth3.github.io/lfb-intelligence/) |
| See the costed recommendations in detail | [Extended report](https://labarth3.github.io/lfb-intelligence/enhanced-report.html) |
| See the fire stations on a map | [Fire station map](https://labarth3.github.io/lfb-intelligence/maps/stations.html) · [Population density and stations map](https://labarth3.github.io/lfb-intelligence/maps/density.html) |
| See how the data is collected and stored | [The data warehouse](#the-data-warehouse) below |
| Check the quality of the latest data | [Data quality report](docs/data-quality.md) |
| Use the ready-made tables | [`data/gold/`](data/gold) (CSV, updated automatically) |
| Understand the code | [Technical section](#technical-section) below |

---

## Background

The London Fire Brigade is one of the largest fire and rescue services in the world: around a hundred fire stations serving almost 9 million people. Its target is for **the first fire engine to arrive within 6 minutes** of the emergency call.

The LFB publishes the details of every call-out since 2009 as open data. This project uses that data: **2.67 million fire engine dispatches**, each with the time of the call, the area, the station the engine came from and how long it took.

The project started during my **Data Analyst training at DataScientest** (February 2026, team of 4). I then extended it on my own with the automated part.

## What I found

| What is measured | Result |
| --- | --- |
| Average time to arrive at the scene | **5 min 54 s** |
| Call-outs meeting the 6-minute target | **60%** (4 in 10 arrive late) |
| Share of calls that are false alarms | **52%**, costing around £39 million a year |
| Gap between central London and the outskirts | **48 seconds** slower on the outskirts |

**Four main lessons:**

1. **Most of the delay is on the road.** Driving accounts for about 78% of the total time. What matters most is the distance between the station and the incident, not how fast crews leave the station.
2. **False alarms tie up a lot of resources.** More than one call in two. They are more common in deprived areas, probably because alarm systems there are older.
3. **The outskirts are at a structural disadvantage.** Stations are further apart, and no internal reorganisation can make up for that distance.
4. **Traffic matters.** At rush hour, response times grow by 25 to 45 seconds.

**A surprising finding:** in 2014, London closed 10 fire stations to save money. Yet these were among the fastest stations (5.2 minutes on average, against 5.9 for those that stayed open).

Based on these findings, I propose **six costed actions** (mobile units on the outskirts, a second check before responding to automatic alarms, traffic-aware routing…) that could raise the share of call-outs on target from **60% to 72%** by 2030. Everything is detailed in the [extended report](https://labarth3.github.io/lfb-intelligence/enhanced-report.html).

## How the automated monitoring works

```
  Public data                   Program (pipeline.py)             Results
 ─────────────────────        ─────────────────────────        ─────────────────────
  London Fire Brigade  ──┐
  Weather (Met Office) ──┤──▶  fetches, cleans,          ──▶   up-to-date indicators
  Traffic (TfL)        ──┤     computes the indicators         on the website and Notion
  Population (ONS)     ──┘
```

Every 6 hours, GitHub runs the program automatically. It:

1. **fetches** the latest file published by the London Fire Brigade, along with the weather, traffic and the population of each borough;
2. **computes** the indicators for the latest month available: average response time, share of call-outs within 6 minutes, slowest boroughs, 12-month trend;
3. **publishes** the results on the project website and, if configured, on a Notion dashboard.

If a source does not respond, the program uses a fallback value instead of stopping.

## The maps

Three interactive maps come with the analysis ([all maps](https://labarth3.github.io/lfb-intelligence/maps/)):

| Map | What it shows |
| --- | --- |
| [Fire stations](https://labarth3.github.io/lfb-intelligence/maps/stations.html) | The 113 London Fire Brigade stations: 103 active (blue) and the 10 closed in 2014 (red). Click a dot for the name and address. |
| [Population density and stations](https://labarth3.github.io/lfb-intelligence/maps/density.html) | Residents per km² in each of the 33 boroughs (2021 census, with 1999 to compare), with the stations on top. Hover over a borough for its population, density and number of stations. The panel at the top right switches views. |
| [Density in 1999](https://labarth3.github.io/lfb-intelligence/maps/density-1999.html) | The first version of the density map, 1999 figures only. |

Each map also has its own standalone repository, for anyone who wants to reuse just that map: [LFB-Map](https://github.com/Labarth3/LFB-Map) (stations, with the list as a CSV file) and [LFB London Density Heatmap](https://github.com/Labarth3/LFB_London_Density_Heatmap) (density map and the program that builds it).

**What they show:** central London is both very dense and well covered (Tower Hamlets, the densest borough with 15,700 residents per km², has 5 stations), while some crowded outer boroughs have few (Haringey and Harrow each have more than 260,000 residents and 2 stations). Most of the 10 stations closed in 2014 were in central London. These are indications only, since a station also covers neighbouring boroughs.

## The data warehouse

The pipeline above answers "how are things going this month?". The warehouse answers "how have things changed since 2009?". It keeps **every** incident and every fire engine sent since January 2009, cleaned and organised, and updates itself.

```mermaid
flowchart LR
    subgraph Sources
        A[London Datastore<br/>LFB files, monthly]
        B[Open-Meteo<br/>hourly weather since 2009]
        C[TfL + Open-Meteo<br/>live, every 30 min]
    end
    subgraph "Monthly job (every Monday)"
        D[1. Extract<br/>download only files<br/>whose hash changed]
        E[2. Clean<br/>one format for all years<br/>Parquet = silver layer]
        F[3. Load<br/>DuckDB star schema]
        G[4. Quality checks<br/>stop if data is wrong]
        H[5. Gold tables<br/>small CSV files]
    end
    A --> D --> E --> F --> G --> H
    B --> E
    C -->|snapshots branch| F
    H --> I[data/gold/*.csv<br/>docs/data-quality.md]
```

**In plain words:**

1. **Extract, only what changed.** The LFB publishes its data as 9 large files (about 1 GB in total). Each file has a fingerprint (hash). Every Monday the job compares the fingerprints with those of the last run: old files never change, so in practice only the file of the current period is downloaded again, once a month, when the LFB publishes its update. The first run loads everything since 2009. Running the job twice is harmless.
2. **Clean, the same way for every year.** Over 17 years the LFB has changed its formats: CSV or Excel files split over several sheets, dates written day-first, month-first or `01-Jan-09`, times on a 12-hour clock, incident numbers ending in `.00`, missing GPS positions. The cleaning step turns all of them into the same columns and types, and rebuilds missing GPS positions from the British National Grid coordinates. The result is stored as Parquet files (a compact table format), one per published file.
3. **Load into a star schema.** A DuckDB database (a database in a single file, no server) organises the data the way an analyst queries it: two fact tables (incidents, fire engines sent) surrounded by dimensions (date, borough, fire station, incident type, delay reason, weather of that hour).
4. **Check before publishing.** 13 automatic checks: tables not empty, every engine linked to an incident, every month present since 2009, no date in the future, call times consistent… A blocking error stops the job, nothing is published and an issue is opened. The latest report is in [docs/data-quality.md](docs/data-quality.md).
5. **Publish small tables.** Monthly and daily summaries are exported to [`data/gold/`](data/gold), small enough to open in Excel, Power BI or pandas.

**Why also record traffic and weather every 30 minutes?** LFB incidents are only published once a month, so "real time" does not make sense for them. Road traffic, however, is only available live: if nobody records it, it is lost. A separate job saves the status of London's main roads (TfL) and the current weather to the [`snapshots` branch](../../tree/snapshots). When the LFB publishes the matching month, the two can be compared: are fire engines slower on days of heavy traffic?

### Star schema

```mermaid
erDiagram
    fact_incident }o--|| dim_date : date_key
    fact_incident }o--|| dim_borough : borough_code
    fact_incident }o--|| dim_incident_type : incident_type_key
    fact_incident }o--o| dim_weather_hour : weather_hour
    fact_mobilisation }o--|| fact_incident : incident_number
    fact_mobilisation }o--|| dim_date : date_key
    fact_mobilisation }o--|| dim_station : station_key
    fact_mobilisation }o--o| dim_delay : delay_code_id
```

| Table | One row per | Main columns |
| --- | --- | --- |
| `fact_incident` | emergency call | time of call, borough, ward, GPS position, incident type, first and second engine arrival time, number of engines, cost, within 6 minutes |
| `fact_mobilisation` | fire engine sent | station, order of arrival, turnout time (call to departure), travel time, delay reason |
| `dim_date` | day since 2009 | year, month, weekday, season, before/after the 2014 closures |
| `dim_borough` | London borough | Census 2021 population and density |
| `dim_station` | fire station | code, borough, position, closed in 2014 or not |
| `dim_incident_type` | type | Fire / False Alarm / Special Service, and detail |
| `dim_weather_hour` | hour since 2009 | temperature, rain, snow, wind |
| `fact_road_status` | road per live reading | TfL status (Good, Moderate, Serious…) |

### Gold tables (`data/gold/`)

| File | Content |
| --- | --- |
| `monthly_london.csv` | incidents by type, response times (mean, median, 90th percentile), share within 6 min, turnout and travel times |
| `monthly_borough.csv` | the same per borough, plus incidents per 1,000 residents |
| `station_monthly.csv` | per station: engines sent, first to arrive, sent outside their area, times |
| `daily_london_weather.csv` | incidents and response times per day, with the weather of the day |
| `incidents_by_hour_and_weekday.csv` | when calls happen and how fast engines arrive |
| `delay_reasons_yearly.csv` | reasons for delays recorded by crews, per year |
| `daily_road_status.csv` | share of main roads disrupted per day (live readings) |

### Using the warehouse yourself

```bash
pip install -r requirements.txt
python -m lfb_warehouse pull     # download the clean Parquet files (~150 MB) built by the job
python -m lfb_warehouse build    # build the DuckDB database (a few seconds)
python -m lfb_warehouse sql "SELECT year, count(*) FROM fact_incident JOIN dim_date USING (date_key) GROUP BY year ORDER BY year"
```

Or rebuild everything from the LFB files: `python -m lfb_warehouse run` (about 30 minutes the first time).

## My contribution to the team

- Prepared the recent data (2021 to 2025), whose format had changed.
- Combined every file from 2009 to 2025 into one consistent dataset.
- **Joined the two sources**: incidents (what happened) and mobilisations (which engines were sent, and how long they took). This is the step that makes the whole analysis possible.
- Checked data quality with charts.
- Built a Power BI dashboard on operational activity.
- Then, on my own: the automated monitoring, the data warehouse, the interactive reports and the maps.

## Glossary

| Term | Meaning |
| --- | --- |
| **LFB** | London Fire Brigade |
| **Borough** | One of London's 33 local districts |
| **Mobilisation** | One fire engine sent to an incident. An incident can involve several. |
| **Response time** | Time between the call and the arrival of the first fire engine |
| **Inner / Outer London** | Central London / the outskirts |
| **Pipeline** | A program that automatically chains fetching, cleaning and computing data |
| **API** | A web address that serves data to a program rather than to a person |
| **Data warehouse** | A database organised for analysis, which keeps the full history |
| **Star schema** | A way of organising a warehouse: a central table of events (facts) linked to descriptive tables (dimensions) |
| **Parquet** | A compressed table file format, much smaller and faster to read than CSV |
| **Incremental load** | Reloading only what changed since the last run, instead of everything |

---

## Technical section

### Repository contents

```
├── pipeline.py                 Live indicators: data collection, calculations, export
├── notion_sync.py              Publishes the indicators to Notion
├── lfb_warehouse/              The data warehouse
│   ├── catalogue.py            1. lists and downloads the LFB files
│   ├── clean.py                2. cleans every file into the same format
│   ├── ingest.py               incremental load (manifest of file hashes)
│   ├── weather.py              hourly weather since 2009 (Open-Meteo)
│   ├── sql/warehouse.sql       3. star schema (DuckDB)
│   ├── sql/gold.sql            5. gold tables
│   ├── quality.py              4. quality checks and report
│   └── snapshot.py             live traffic and weather reading
├── maps/
│   └── build_density_map.py    rebuilds the density map (folium)
├── data/
│   ├── gold/                   ready-made tables, updated by the monthly job
│   └── reference/              fire stations, Census 2021 population, 1999 borough boundaries
├── tests/                      automatic tests (pytest)
├── requirements.txt            Required Python libraries
├── .env.template               Template for the access keys
├── notebooks/
│   └── 01_merge_incidents_mobilisations.ipynb   Joining the two sources (Google Colab)
├── analysis/                   analyses on the warehouse (time trends, 2014 closures, weather)
├── docs/                       The website: interactive reports, maps (docs/maps/), quality report
└── .github/workflows/
    ├── lfb_pipeline.yml        live indicators, every 6 hours
    ├── warehouse.yml           warehouse update, every Monday
    ├── snapshots.yml           traffic and weather reading, every 30 minutes
    └── tests.yml               tests on every change
```

### Running the project on your computer

Requires Python 3.11 or later.

```bash
git clone https://github.com/Labarth3/lfb-intelligence.git
cd lfb-intelligence
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.template .env          # optional: add your access keys

python pipeline.py             # full run
python pipeline.py --source weather   # a single source
python pipeline.py --dry-run   # fetch without saving anything
```

Results are written to `output/dashboard_data.json`, the history to `data/lfb_live.db` (SQLite) and the log to `logs/`.

### How the indicators are computed

- **LFB data**: the program reads the [London Datastore](https://data.london.gov.uk/dataset/london-fire-brigade-mobilisation-records) catalogue, picks the most recent file (CSV or Excel), downloads it only if it has changed, then works on the last 30 days published.
- **6-minute target**: measured on the first engine to arrive (`PumpOrder = 1`), as in the LFB's official performance reports.
- **Indicators**: mean, median and 90th percentile response time, share within 6 minutes, travel and turnout times, slowest boroughs, monthly trend, breakdown by incident type.
- **Population**: ONS Census 2021 (tables TS001 and TS006) via the [Nomis](https://www.nomisweb.co.uk/sources/census_2021_ts) API.
- **Fallback values**: seasonal averages for weather, time of day for traffic, a copy of the official census figures.

### Access keys for the automated run

All of them are optional. Add them under **Settings → Secrets and variables → Actions → New repository secret**:

| Name | Purpose | Where to get it |
| --- | --- | --- |
| `MET_OFFICE_API_KEY` | Live weather | [datahub.metoffice.gov.uk](https://datahub.metoffice.gov.uk), *Site Specific* API, free |
| `TFL_APP_KEY` | Higher request limit on the traffic API | [api-portal.tfl.gov.uk](https://api-portal.tfl.gov.uk) |
| `NOTION_API_KEY` | Publishing to Notion | [notion.so/my-integrations](https://www.notion.so/my-integrations), then share the page with the integration |
| `NOTION_DASHBOARD_PAGE_ID` | Notion page to update | The ID at the end of the page's address |

### Sources

- London Fire Brigade: [incident records](https://data.london.gov.uk/dataset/london-fire-brigade-incident-records) and [mobilisation records](https://data.london.gov.uk/dataset/london-fire-brigade-mobilisation-records), London Datastore, Open Government Licence
- Met Office DataHub (weather), TfL Unified API (traffic), ONS Census 2021 (population), English Indices of Deprivation 2019, HMICFRS 2024 inspection report
- Historical and current weather: [Open-Meteo](https://open-meteo.com/) (CC BY 4.0)
- Maps: borough boundaries and 1999 density from the London Datastore (*Land Area and Population Density, Ward and Borough*); background © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors

Raw data files (about 1 GB) are not stored in the repository. The clean Parquet files are attached to the [`warehouse-data` release](../../releases/tag/warehouse-data); only the small gold tables are committed.

### Limitations and next steps

- The LFB publishes its data about a month late, so the indicators describe the latest month available, not the current day.
- The analysis describes the past. Next step: predict response times from weather, traffic, borough and time of day, and flag likely false alarms in advance.

### Tools

Python (pandas, NumPy, SciPy) · DuckDB · SQL · Parquet · pytest · SQLite · Power BI / DAX · Chart.js · Leaflet · folium · GitHub Actions · Notion API

---

**Rayan Belharat** · Data Analyst
