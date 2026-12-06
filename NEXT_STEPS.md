# Next steps (things to do by hand)

## What was verified locally (6 December 2026)

- Full backfill from the Eskom Data Portal: 1,728 snapshots downloaded, 614 loaded,
  1,114 rejected as ambiguous (comma decimals), 267 days of data.
- `make load`, `make dbt` (25/25 pass), `make train`, `make predict`, the API and the
  front end all ran against the local PostgreSQL database.
- `make test` (38 Python tests passed, 1 skipped, plus 5 Vitest tests) and `make lint` pass.
- The whole `eskom_grid_daily` DAG ran successfully with `airflow dags test` on Airflow 3.4,
  in a scratch virtual environment set up the same way as `make airflow-setup`.
  The `make airflow-setup` and `make airflow-test` targets themselves were not run.

## 1. Before pushing

- [ ] Read the README and change anything that doesn't sound like you. Check the
      findings table against your own run (`make train` and the SQL in the dbt marts).
- [ ] Push to GitHub yourself (nothing was pushed). Data files, models and `.env` are git-ignored.

## 2. Screenshots to capture (save in `docs/screenshots/`)

See `docs/screenshots/README.md` for the full list. In short:

- [ ] `api_docs.png`: `make api`, open http://localhost:8000/docs
- [ ] `airflow_dag.png`: `make airflow-setup`, then `airflow standalone` with the env
      vars from the `airflow-test` target. Trigger the DAG, screenshot the graph view.
- [ ] `dbt_lineage.png`: `cd dbt && ../.venv/bin/dbt docs generate --profiles-dir . && ../.venv/bin/dbt docs serve --profiles-dir .`
- [ ] The five Power BI screenshots (section 3).
- [ ] Optional: retake `frontend_forecast.png` on the day you publish, so the date is current.

## 3. Power BI (needs Windows and Power BI Desktop, free)

- [ ] Build the report with `powerbi/README.md` (queries in `power_query.m`, measures
      in `measures.dax`). About an hour.
- [ ] Save it as `powerbi/grid_demand_outages.pbix`. It's small enough to commit, but
      check that it has no credentials saved in it.
- [ ] Optional: publishing to the Power BI service needs a work or school account.

## 4. AWS S3 (optional, needs an AWS account)

Not verified: no AWS resources were created.

- [ ] Create a bucket in `af-south-1` and an IAM user or role (`docs/snowflake_setup.md`, section 1).
- [ ] Set `S3_BUCKET` and `AWS_PROFILE` in `.env`, run `make ingest`, and check files land in S3.
- [ ] Set a billing alert first.

## 5. Snowflake (optional, needs a Snowflake trial account)

Not verified: the SQL in `snowflake/` and `src/gridplatform/warehouse/snowflake_loader.py`
were written but never run against Snowflake.

- [ ] Sign up for a 30-day trial (choose AWS, region Africa (Cape Town) if offered).
- [ ] Follow `docs/snowflake_setup.md` sections 2 and 3: storage integration, stage,
      `COPY INTO`, the view, then `DBT_TARGET=snowflake` dbt build.
- [ ] Things most likely to need fixing: the `include_metadata` option with
      `match_by_column_name` in `02_copy_into.sql`, and quoted column names with
      spaces in the landing tables.
- [ ] Take `snowflake_tables.png` once it works.

## 6. Keep the data growing

The portal only keeps a rolling window. The project gets better the longer it collects:

- [ ] Run `make pipeline` daily (or keep Airflow running) so no day is lost.
- [ ] Re-run `make train` every few weeks and update the results in the README.

## 7. Things I could not verify

- Whether Eskom's media API keeps working the same way. If the portal changes, check
  `src/gridplatform/ingestion/eskom_client.py` first.
- The real load-shedding stages. `estimated_stage` is MW shed / 1,000, not Eskom's
  announced stage. Compare a few days with news reports before quoting stages.
- The April 2022 load-shedding days in the data (5 of 7 days). They come straight
  from Eskom's "Manual Load Reduction" column, but check them against news reports
  before quoting them.
