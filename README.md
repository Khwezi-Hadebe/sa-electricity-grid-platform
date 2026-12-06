# SA Electricity Grid Platform

One dataset, one question, four ways in. I built this platform on public Eskom data
to answer a question every South African has asked: **will there be load-shedding
tomorrow?** Each part of the system matches one kind of role I'm applying for:

| Role | Part of the system | Where |
|---|---|---|
| Data engineer | Daily Airflow pipeline: Eskom → S3 → Snowflake/PostgreSQL → dbt | `src/gridplatform/ingestion`, `warehouse`, `airflow/`, `dbt/`, `snowflake/` |
| Data analyst | Power BI report on demand, breakdowns and load-shedding | `powerbi/` |
| Data scientist | Day-ahead demand forecast and load-shedding probability, with baselines | `src/gridplatform/forecasting`, `reports/` |
| Software engineer | FastAPI service and React front end showing tomorrow's forecast | `src/gridplatform/api`, `frontend/` |

![The front end showing the forecast for 7 December 2026](docs/screenshots/frontend_forecast.png)

## The problem

Load-shedding is Eskom's way of avoiding a national blackout: when available supply
can't meet demand, it switches areas off in rotation, in "stages" of roughly 1,000 MW
each. In 2022 and 2023 it was almost daily, and it cost the economy billions of rand
a month. Businesses, hospitals and households planned their days around it.

Eskom publishes hourly data about the grid on its [Data Portal](https://www.eskom.co.za/dataportal/):
demand, generation by source, breakdowns and how much load was shed. But the portal
only shows the last 7 to 14 days. If you want history, you have to collect it
yourself, every day. That collection is the backbone of this project.

## What I found in the data

These numbers come from the 267 days of Eskom data I could recover between April 2022
and December 2026 (220 of them with a full day of supply data). Queries are in the dbt marts.

| | 2022-23 | 2025-26 |
|---|---:|---:|
| Full days of data | 89 | 131 |
| Days with load-shedding | 85 (96%) | 4 (3%) |
| Average hours of load-shedding per day | 21.0 | 0.4 |
| Average capacity lost to breakdowns | 15.8 GW | 11.1 GW |
| Average daily peak residual demand | 26,860 MW | 25,700 MW |
| Diesel and gas generation per day | 11.7 GWh | 6.4 GWh |

- **Breakdowns drive load-shedding.** Across days, the capacity lost to unplanned
  breakdowns correlates strongly with hours of load-shedding (r = 0.76, 175 days).
  The drop of almost 5 GW in breakdowns lines up with the end of daily load-shedding.
  Demand fell only about 1 GW over the same period.
- **Evenings were worst.** In 2022-23 the average load shed peaked at 19:00
  (about 2.9 GW, against about 1.6 GW overnight), when people come home and cook.
- **Less diesel.** Eskom's open-cycle gas turbines (which burn diesel and are very
  expensive to run) generated about 45% less energy per day in 2025-26.
- **Residual demand is falling.** The demand Eskom's own fleet has to meet has drifted
  down, partly because of private rooftop solar. This matters for forecasting (below).

## Architecture

```mermaid
flowchart LR
    subgraph Source
        E[Eskom Data Portal<br/>WordPress media API<br/>rolling 7-14 day CSVs]
    end

    subgraph Airflow["Airflow DAG: eskom_grid_daily (09:00 SAST)"]
        I[ingest x3 datasets] --> L[load_warehouse] --> D[dbt build] --> P[forecast_tomorrow]
    end

    E -->|latest snapshot| I
    I --> R[(Raw landing zone<br/>data/raw locally<br/>S3 in the cloud)]
    R --> L
    L -->|local| PG[(PostgreSQL<br/>raw.eskom_observations)]
    L -->|cloud: COPY INTO| SF[(Snowflake<br/>landing tables + unpivot view)]
    PG --> D
    SF --> D
    D --> M[(Marts<br/>fct_grid_hourly<br/>fct_grid_daily<br/>dim_date)]
    M --> P
    P --> ML[(ml.daily_forecast<br/>ml.hourly_demand_forecast)]
    M --> BI[Power BI report]
    ML --> API[FastAPI] --> FE[React front end]
    M --> API
```

How it works:

1. **Ingest.** The download links on the portal's pages go stale (they point at an old
   upload folder), so I ask the portal's WordPress media API for the actual files. Every
   time Eskom republishes a file, the old copy stays in the media library with a number
   on the end. That archive is what let me backfill history to 2022. Each snapshot is
   saved unchanged, keyed by publish time, locally and (if configured) in S3.
2. **Load.** Snapshots are parsed into a long format (one row per snapshot, hour and
   metric) and loaded with PostgreSQL `COPY`. Long format means a new or renamed Eskom
   column never breaks the load. `raw.load_log` records each snapshot, so re-runs don't
   duplicate anything.
3. **Model.** dbt keeps the most recently published value for each hour (snapshots overlap,
   and Eskom revises recent hours), pivots metrics into columns, and builds hourly and daily
   facts. Each `dbt build` runs the seed, 7 models and 17 data tests.
4. **Forecast.** A daily batch job forecasts tomorrow and writes the result to the `ml` schema.
5. **Serve.** FastAPI reads the forecast and recent history; the React app shows them.

The cloud path swaps the local folder for S3 and PostgreSQL for Snowflake. Snowflake loads
the raw CSVs with `COPY INTO` and a view turns them into the same long format, so the dbt
models are identical for both. See [docs/snowflake_setup.md](docs/snowflake_setup.md).

## Data quality problems I had to deal with

The portal's archive is messy, and I'd rather show that than hide it:

- **Gaps.** The archive has bursts of snapshots (August 2022 to February 2023, then
  2025-26) and almost nothing from March 2023 to February 2025. So the history covers
  about 267 days, not four and a half years. That's the honest limit of the public
  source, and the main reason the daily pipeline matters: from now on, no day is lost.
- **Ambiguous decimals.** In some 2022 files the decimal separator is a comma inside a
  comma-separated file: `20949,957` could be one number or two. Rows have more fields
  than the header. I reject those files (and log why in `raw.load_log`) rather than guess.
  1,114 of 1,728 snapshots were rejected this way, mostly from a burst in September 2022
  when Eskom republished every half hour. Because snapshots overlap, little time is lost.
- **Semicolon files.** Other 2022 files use semicolons and decimal commas. Those are
  unambiguous, so the parser reads them.
- **Publishing delay.** On 6 December the demand file only has actuals up to the end of
  4 December, and the generation file is further behind. A "tomorrow" forecast can
  therefore only use data from three days earlier. Every feature follows that rule.

## Results: the models

Full output: [reports/model_evaluation.md](reports/model_evaluation.md) (`make train` regenerates it).

**Demand (data scientist).** Day-ahead forecast of hourly residual demand. A gradient
boosting model predicts the *change* from the same hour three days earlier, using calendar
features (hour, weekday, month, SA public holidays) and lagged demand. I first predicted
the demand level directly, and it did worse than the naive baselines: residual demand
has drifted down since 2022, and tree models can't predict values lower than anything
they've seen. Tested on 2026 (trained on 2022-2025), each comparison on the same hours:

| Compared with | Hours | My model MAPE | Baseline MAPE |
|---|---:|---:|---:|
| Persistence (same hour 3 days earlier) | 1,032 | 7.5% | 8.5% |
| Seasonal naive (same hour a week earlier) | 576 | 6.5% | 6.4% |
| Eskom's own forecast | 720 | 6.6% | 3.9% |

My model beats persistence and ties seasonal naive. Eskom's forecast is clearly better.
That's expected: Eskom forecasts closer to the hour, uses weather data and has far more
history. Weather is the obvious next feature.

**Load-shedding tomorrow.** A logistic regression on recent load-shedding, recent
breakdowns and last week's peak demand. The labelled days fall into two blocks (2022-23
with load-shedding almost every day, 2025-26 with almost none), so a single
"past vs future" split leaves the training set with only one class. I used blocked
cross-validation instead, holding out one month at a time:

| Model | Days | Accuracy | Precision | Recall | Brier score |
|---|---:|---:|---:|---:|---:|
| Logistic regression | 135 | 0.95 | 0.96 | 0.92 | 0.043 |
| Persistence (latest known day) | 135 | 0.96 | 0.97 | 0.95 | 0.037 |

The model does no better than "tomorrow will be like the latest day we know about".
Load-shedding comes in long spells, so persistence is very hard to beat with daily data
alone, and blocked cross-validation isn't a strict forward-in-time test. What the model
adds is a probability, and it reacts to breakdowns rising before load-shedding has
started. I'd want more history with spells starting and ending before claiming more.

## Tech stack

| Area | Tools |
|---|---|
| Language | Python 3.12, TypeScript, SQL |
| Ingestion | requests, pandas, boto3 (S3) |
| Orchestration | Apache Airflow 3.4 (TaskFlow API, dynamic task mapping) |
| Warehouse | PostgreSQL 17 locally; Snowflake (storage integration, external stage, COPY INTO) |
| Transformation | dbt Core 1.12 (dbt-postgres, dbt-snowflake), custom generic test, adapter dispatch macro |
| Machine learning | scikit-learn (HistGradientBoostingRegressor, LogisticRegression), holidays |
| API | FastAPI, Pydantic, SQLAlchemy |
| Front end | React 19, Vite, Recharts, Vitest |
| BI | Power BI (Power Query M, DAX) |
| Quality | pytest, ruff (lint and format), Prettier, TypeScript strict mode |

## Run it locally

You need: [uv](https://docs.astral.sh/uv/), Node.js 20+, and a local PostgreSQL server
(I use Postgres.app) with `psql` and `createdb` on your PATH. No cloud account is needed.

```bash
# 1. Install Python (3.12 via uv) and front-end dependencies
make setup

# 2. Create the database sa_electricity_grid_platform
make db

# 3. Download data. The full archive takes about 30 minutes and ~35 MB:
make backfill
#    or, to try the pipeline and API quickly, only the newest 20 snapshots of each
#    dataset (enough for load, dbt and the API, but `make train` needs the full history):
#    .venv/bin/python -m gridplatform.cli ingest --backfill --limit 20

# 4. Load PostgreSQL, build the dbt models and tests
make load
make dbt

# 5. Train the models (writes reports/model_evaluation.md) and forecast tomorrow
make train
make predict

# 6. Start the API (http://localhost:8000/docs) and, in a second terminal, the front end
make api
make frontend        # open http://localhost:5173
```

After that, `make pipeline` does the daily run (ingest, load, dbt, predict) by hand.
`make help` lists every command. Configuration is read from environment variables or a
`.env` file; copy `.env.example` to start. Everything has a working local default.

### Airflow

Airflow pins many shared libraries, so it gets its own virtual environment:

```bash
make airflow-setup   # .venv-airflow with Airflow 3.4
make airflow-test    # runs the whole eskom_grid_daily DAG once with `airflow dags test`
```

I ran the full DAG this way: all four steps succeeded against the local database.
To run the scheduler and UI, use `airflow standalone` with the same environment variables
as in the `airflow-test` target.

### Tests and linting

```bash
make test   # 38 Python tests (unit + one PostgreSQL integration test) and Vitest
make lint   # ruff, Prettier, TypeScript type check
```

The PostgreSQL integration test creates its own database (`sa_electricity_grid_platform_test`)
and skips if no server is running. The DAG test runs only in the Airflow environment.

### Databases and services

| Name | What | Created by |
|---|---|---|
| `sa_electricity_grid_platform` (PostgreSQL) | Schemas `raw`, `staging`, `analytics`, `reference`, `ml` | `make db`, loader, dbt, predict |
| `sa_electricity_grid_platform_test` (PostgreSQL) | Throwaway database for the integration test | pytest |
| FastAPI on port 8000 | API | `make api` |
| Vite on port 5173 | Front end (proxies `/api` to port 8000) | `make frontend` |
| S3 bucket, Snowflake account | Optional cloud path | You, see `docs/snowflake_setup.md` |

## API

| Endpoint | Returns |
|---|---|
| `GET /health` | API and database status |
| `GET /api/forecast/tomorrow` | Load-shedding probability, a plain-language answer, peak demand and 24 hourly demand values. `is_for_tomorrow` is false if the pipeline hasn't run today. |
| `GET /api/history?days=30` | Recent days: peak demand, breakdowns, load-shedding hours, estimated stage |

The routes depend on a repository interface, so the tests use an in-memory fake instead
of a database.

## Repository layout

```
src/gridplatform/
  config.py           settings from environment variables
  cli.py              ingest | load | train | predict
  ingestion/          Eskom client, dataset definitions, CSV parsing, raw store (local/S3)
  warehouse/          PostgreSQL raw schema and loader; Snowflake COPY INTO runner
  forecasting/        features, demand model, load-shedding model, train/predict pipeline
  api/                FastAPI app, response schemas, repository
airflow/dags/         daily pipeline and weekly retrain DAGs
dbt/                  staging and mart models, tests, SA public holidays seed
snowflake/            set-up, COPY INTO and long-format view
powerbi/              Power Query M, DAX measures, data model and page-by-page build guide
frontend/             React + Vite app
reports/              model evaluation output
tests/                pytest suite
```

## Limitations

- The history is patchy (about 267 days) because the public archive is. Results will
  get more reliable as the daily pipeline collects data.
- `estimated_stage` divides MW shed by 1,000. Eskom's real stage definitions vary, so
  this is a rough guide, not the announced stage.
- The forecast is national. It says nothing about a particular suburb's schedule, which
  depends on municipal schedules.
- I haven't run the S3 and Snowflake path against real accounts yet (see `NEXT_STEPS.md`).

## Next steps

- Add weather (temperature drives winter evening peaks) from a free source such as
  Open-Meteo, and compare again with Eskom's forecast.
- Recover the ambiguous 2022 files: a parser could use the fact that every row must
  have exactly as many values as the header to split numbers, and check results against
  overlapping clean snapshots.
- Add the "available capacity" dataset (it stopped updating in early 2026) to model the
  gap between supply and demand directly.
- Deploy the API and front end (for example a container on AWS App Runner) with the
  forecast refreshed by the Airflow DAG.
- Data quality alerts in Airflow when a snapshot is rejected or the source goes stale.

Data: Eskom Data Portal. This is a personal portfolio project, not affiliated with Eskom.
