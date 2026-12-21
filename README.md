# Do London's firefighters arrive in time?

![Project banner](docs/img/banner.png)

**In short:** I analysed 15 years of London Fire Brigade (LFB) call-outs to understand why fire engines sometimes take more than 6 minutes to arrive, and what could be done about it. I then automated the follow-up: a program fetches the latest public data several times a day and recalculates the indicators, with no manual work.

| I want to… | Go to |
| --- | --- |
| Read the findings, no technical background needed | [Interactive report](https://labarth3.github.io/lfb-intelligence/) |
| See the costed recommendations in detail | [Extended report](https://labarth3.github.io/lfb-intelligence/enhanced-report.html) |
| See the fire stations on a map | [Fire station map](https://labarth3.github.io/LFB-Map/) · [Population density and stations map](https://labarth3.github.io/LFB_London_Density_Heatmap/) |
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

## My contribution to the team

- Prepared the recent data (2021 to 2025), whose format had changed.
- Combined every file from 2009 to 2025 into one consistent dataset.
- **Joined the two sources**: incidents (what happened) and mobilisations (which engines were sent, and how long they took). This is the step that makes the whole analysis possible.
- Checked data quality with charts.
- Built a Power BI dashboard on operational activity.
- Then, on my own: the automated monitoring, the interactive reports and the maps.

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

---

## Technical section

### Repository contents

```
├── pipeline.py                 Main program: data collection, calculations, export
├── notion_sync.py              Publishes the indicators to Notion
├── requirements.txt            Required Python libraries
├── .env.template               Template for the access keys
├── notebooks/
│   └── 01_merge_incidents_mobilisations.ipynb   Joining the two sources (Google Colab)
├── docs/                       The website: interactive reports and images
└── .github/workflows/
    └── lfb_pipeline.yml        Automatic run every 6 hours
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

Raw data files (several GB) are not stored in the repository.

### Limitations and next steps

- The LFB publishes its data about a month late, so the indicators describe the latest month available, not the current day.
- The analysis describes the past. Next step: predict response times from weather, traffic, borough and time of day, and flag likely false alarms in advance.

### Tools

Python (pandas, NumPy, SciPy) · SQLite · Power BI / DAX · Chart.js · Leaflet · GitHub Actions · Notion API

## Related projects

- [LFB-Map](https://github.com/Labarth3/LFB-Map): map of the 113 fire stations, including the 10 closed in 2014
- [LFB London Density Heatmap](https://github.com/Labarth3/LFB_London_Density_Heatmap): population density by borough, overlaid with the fire stations

---

**Rayan Belharat** · Data Analyst
