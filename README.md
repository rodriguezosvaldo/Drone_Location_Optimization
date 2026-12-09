# Data-Driven Optimization of Drone Deployment for Emergency Response

> **Status: archived research repository.** This repository documents the data preparation, analysis, and terminal-based optimization work done with Louisville Metro Emergency Services (MetroSafe). It is kept functional but is no longer developed.
> The optimization software continues as a general-purpose application in its own repository: **[Drone_Dock_Optimizer](https://github.com/rodriguezosvaldo/Drone_Dock_Optimizer)**.

## Project Overview
Unmanned aerial systems (UAS), or drones, are increasingly used by public safety agencies to improve situational awareness and reduce emergency response times. Many U.S. cities have adopted “Drone as First Responder” programs, where drones provide real-time visual information to support police, fire, and EMS operations.

Louisville Metro Emergency Services (MetroSafe) has launched a pilot drone program using rooftop docking stations across the city. While promising, current drone placements are not consistently meeting expected response times.

This project analyzes the existing deployment system and develops data-driven strategies to optimize drone station locations. Using data analysis, geographic visualization, and optimization modeling, it evaluates how different deployment configurations impact response performance.

## Research Objectives
1. **Assess the performance of the current drone deployment system** — patterns in incident locations, drone utilization, and response times from historical incident and flight data.
2. **Develop an analytical framework to evaluate drone placement decisions** — a mathematical model relating dock locations, incident demand, and response times.
3. **Evaluate deployment scenarios** — how additional docks or alternative placements improve coverage and response time across the city.

## What the code does
1. **Prepare data**: clean raw LMPD incident and JCPS school records, normalize addresses, and geocode them with the [U.S. Census Geocoder](https://geocoding.geo.census.gov/geocoder/) batch API.
2. **Explore patterns**: temporal (month, hour, daily distribution) and geographic (ZIP code) charts and maps.
3. **Optimize dock locations**: a mixed-integer model that picks which docks to open under a budget to maximize incidents covered within a target response time, solved with the open-source **HiGHS** solver through **PuLP** (no license needed). It supports:
   - drone speed, response time, and per-drone daily capacity
   - opening a set of *priority docks* first (e.g. stations already installed)
   - the whole county, or only the area around the priority docks
   - all incidents, or only the busiest day (peak day)
   - iterative sweeps of budget and/or response time, ranges of target coverage percentage, and side-by-side scenario comparisons

The model solves its objectives hierarchically: maximize incidents covered (priority-dock coverage first, when enabled), then minimize docks opened, then minimize total distance.

## Repository structure

```
Drone_Location_Optimization/
├── main.py                           # Terminal menu for the optimization
├── src/
│   ├── docks_and_incidents.py        # Dock / Incident classes, coverage, peak day, priority area
│   ├── optimization_model.py         # MaximizeIncidentsCovered (PuLP + HiGHS)
│   └── scenarios.py                  # Iterative / range / comparison runs used by main.py
├── visualizations/
│   ├── map_incidents_and_docks.py    # Folium maps of docks, incidents and assignments
│   └── charts_optimization_results.py
├── data_preparation/
│   ├── data_preparation.py           # LMPD / JCPS cleaning + geocoding pipeline
│   ├── geocode_addresses.py          # Census geocoding (reusable)
│   ├── charts_lmpd_high_priority.py  # Month / hour / ZIP code charts
│   ├── map_zipcode_choropleth.py     # Incidents vs docks by ZIP code
│   ├── analysis_dataflights_document.py       # Flight log PDF report
│   └── visualizations_dataflights_document.py
├── charts_increase_budget.py         # Charts from tables_increase_budget.xlsx
├── charts_increase_response_time.py  # Charts from tables_increase_response_time.xlsx
├── data/                             # Raw data and priority docks list
└── output/                           # Processed datasets, maps, figures and tables
```

## Requirements and installation

- **Python** 3.10+
- Dependencies in `requirements.txt` (PuLP is pinned below 4.0: PuLP 4 changed the API the model uses)
- Internet connection for Census geocoding

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Data sources

| File | Source / purpose |
|------|------------------|
| `data/RAW_crime_data_2025.xlsx` | Louisville Metro open data — 2025 crimes/incidents |
| `data/RAW_Jefferson_County_KY_Schools.csv` | Jefferson County schools (JCPS), candidate dock sites |
| `data/Dataflights.xlsx` | Drone flight/incident log |
| `data/priority_docks.xlsx` | MetroSafe docks already installed (priority docks) |

Reference portal: [Louisville Metro Open Data](https://data.louisvilleky.gov/).

## Usage

All commands run from the project root.

### 1. Cleaning and geocoding

```bash
python -m data_preparation.data_preparation                    # interactive: 1 = LMPD, 2 = JCPS, 3 = both
python -m data_preparation.data_preparation --dataset lmpd     # or jcps / both
python -m data_preparation.geocode_addresses --input in.xlsx --output output/out.xlsx
```

LMPD cleaning removes duplicate incidents and rows without a usable address, normalizes block addresses, keeps High priority incidents (NIBRS mapping in `data_preparation.py`), geocodes, and drops rows without coordinates. Outputs go to `output/clean_and_geocoded_LMPD_data_2025.xlsx` and `output/clean_and_geocoded_JCPS_schools.xlsx`.

### 2. Exploratory charts and maps

```bash
python -m data_preparation.charts_lmpd_high_priority
python -m data_preparation.map_zipcode_choropleth
python -m data_preparation.analysis_dataflights_document
```

Figures are written to `output/figures/`, maps to `output/`.

### 3. Optimization (terminal menu)

```bash
python main.py
```

```
1. Load docks and incidents
2. Map docks and incidents
3. Run optimization (single run or iterative)
4. Sweep coverage percentage range
5. Compare: open docks freely vs priority docks first
6. Exit
```

Option 1 loads `output/docks_JCPS_MetroSafe.xlsx`, `output/clean_and_geocoded_LMPD_data_2025.xlsx` and `data/priority_docks.xlsx` by default (press Enter to accept each, or type another path). Every option then asks for the area, peak-day filter and parameters, with defaults shown in brackets:

| Parameter | Default |
|-----------|---------|
| Incidents a drone can cover per day | 10 |
| Drone speed | 35.8 mph (Skydio X10) |
| Target response time | 2 minutes |
| Budget (docks to open) | 8 |

Maps are saved to `output/*.html` and charts to `output/figures/`. Input files need these columns:

| File | Columns |
|------|---------|
| Incidents | `name`, `latitude`, `longitude`, `date` |
| Docks | `name`, `latitude`, `longitude` |
| Priority docks | `name` (matching the docks file) |

### 4. Charts from result tables

```bash
python charts_increase_budget.py
python charts_increase_response_time.py
```

## Data flow

```mermaid
flowchart LR
  RAW_LMPD[RAW_crime_data_2025.xlsx] --> PREP[data_preparation.py]
  RAW_JCPS[RAW_Jefferson_County_KY_Schools.csv] --> PREP
  PREP --> GEO[geocode_addresses.py]
  GEO --> OUT_LMPD[clean_and_geocoded_LMPD_data_2025.xlsx]
  GEO --> OUT_JCPS[clean_and_geocoded_JCPS_schools.xlsx]
  OUT_LMPD --> CHARTS[charts and maps]
  OUT_JCPS --> CHARTS
  OUT_LMPD --> OPT[main.py: optimization]
  DOCKS[docks_JCPS_MetroSafe.xlsx] --> OPT
  PRIORITY[priority_docks.xlsx] --> OPT
```

## History

The project evolved in three lines of work that are merged into this repository:
- the original analysis with a first Gurobi model (terminal),
- a web interface built on that model (`web-interface` branch),
- the move to the open-source PuLP + HiGHS solver and a public deployment (`newsolver` branch).

The web application now lives in its own repository (see the note at the top).
