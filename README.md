# Do London's firefighters arrive in time?

![Average time for the first fire engine to arrive in London, every year since 2009](docs/img/banner.png)

**In short:** an independent analysis of every incident attended by the London Fire Brigade (LFB) since January 2009, borough by borough. A scheduled job downloads each new month of LFB open data, checks it and recalculates everything, so the report is always up to date with no manual work.

| I want to… | Go to |
| --- | --- |
| See the latest figures, borough by borough | [Live report](https://labarth3.github.io/lfb-intelligence/) |
| See the detailed analyses (code, charts, conclusions) | [Notebooks](analysis/) |
| See the fire stations on a map | [Maps](https://labarth3.github.io/lfb-intelligence/maps/) |
| Check the data quality | [Quality report](docs/data-quality.md) |
| Understand the code | [Technical section](#technical-section) below |

---

## Background

The London Fire Brigade is one of the largest fire and rescue services in the world, with 102 fire stations and a river station serving almost 9 million people. Its attendance standards are for **the first fire engine to arrive within an average of 6 minutes** across London, the second within an average of 8 minutes, and the first within 10 minutes on at least 90% of occasions.

The LFB publishes the details of every incident and every fire engine sent since 2009 as open data. This project uses all of it: **2.06 million incidents and 2.9 million fire engines sent** from January 2009 to October 2026, each with the time of the call, the place, the station the engine came from and how long it took.

The project started as a team project during my **Data Analyst training at DataScientest** (February 2026, team of 4). I then rebuilt and extended it on my own: the data warehouse, the automation, the analyses and the live report.

## What I found

The averages computed here match the figures the LFB publishes in its *Fire Facts* reports to within one second, year after year (5 min 17 s in 2022, 5 min 01 s in 2020, 5 min 33 s in 2015…), which confirms that the data is read correctly.

| In 2025 | Result | LFB standard |
| --- | --- | --- |
| First engine, London average | **5 min 29 s** | 6 min average: met |
| Second engine, London average | **6 min 52 s** | 8 min average: met |
| First engine within 10 minutes | **95.8%** | 90%: met |
| First engine within 6 minutes | **66.8%** | (indicator only) |
| Boroughs whose own average is above 6 minutes | **7 of 33**, all in Outer London | |
| Gap between Inner and Outer London | **43 seconds** (5 min 06 s against 5 min 50 s) | |
| False alarms | **44.8%** of incidents, notional cost £29.8 million (LFB figure) | |

The [live report](https://labarth3.github.io/lfb-intelligence/) shows the same figures for the latest 12 months, updated automatically.

**Main lessons:**

1. **The standard is met, but London is getting slower.** The first engine took 5 min 01 s on average in 2020, 5 min 29 s in 2025 and 5 min 38 s from January to October 2026, the slowest year since the data starts. Demand grew by 40% over the same period (98,600 incidents in 2020, 138,000 in 2025).
2. **The extra time is spent on the road.** Driving is about three quarters of the first engine's time. Between 2020 and 2025, driving time grew by 26 seconds, the time to leave the station by 2 seconds.
3. **The outskirts are structurally slower.** All the boroughs above 6 minutes are in Outer London, where stations are further apart.
4. **The 2014 closures left a mark where they happened.** Within 1 km of the 10 stations closed in January 2014, the first engine took 95 seconds longer in 2015-16 than in 2012-13, against 8 seconds around the stations that stayed open ([notebook 03](analysis/03_2014_station_closures.ipynb)).
5. **Weather drives demand more than delays.** Days above 25 °C bring about twice as many fires as cold days, and heavy rain about twice as many flooding calls, while response times barely change, except on the snowiest days ([notebook 04](analysis/04_weather_and_traffic.ipynb)).

**Borough by borough, with what happened there.** For each borough, the report shows its average, its trend, its slowest month, and the incident reports that the LFB published on its website for that borough (for example the large grass fires in Havering in July and August 2026). These reports are collected every week.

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
| [Fire stations](https://labarth3.github.io/lfb-intelligence/maps/stations.html) | The 102 active London Fire Brigade stations and the Lambeth river station (blue), and the 10 stations closed in 2014 (red). Click a dot for the name and address. |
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
| `monthly_london.csv` | incidents by type, first and second engine times (mean, median, 90th percentile), share within 6 and 10 minutes, turnout and travel times, notional cost of false alarms, and the counts needed to combine months exactly |
| `monthly_borough.csv` | the same per borough, plus fires, false alarms and incidents per 1,000 residents |
| `incident_reports.csv` | the incident reports published on [london-fire.gov.uk/incidents](https://www.london-fire.gov.uk/incidents/) since 2021: date, borough, type, title, summary, number of fire engines and firefighters, link (collected every week) |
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
│   ├── reports.py              incident reports published on the LFB website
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
│   └── exercises/              the same notebooks without the answers
├── docs/                       The website: live report (index.html + app.js), maps (docs/maps/), quality report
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
- **6-minute standard**: the LFB's standard is an *average* of 6 minutes for the first engine across London; the share of engines arriving within 6 minutes is shown as an extra indicator. Measured on the first engine to arrive (`PumpOrder = 1`).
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
- London Fire Brigade: [incident reports](https://www.london-fire.gov.uk/incidents/) and *Fire Facts: incident response times* reports (used to check the figures)
- Met Office DataHub (weather), TfL Unified API (traffic), ONS Census 2021 (population)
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
