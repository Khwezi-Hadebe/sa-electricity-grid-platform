# SA Electricity Grid Platform: common commands. Run `make help` for the list.

PYTHON  := .venv/bin/python
DBT     := $(CURDIR)/.venv/bin/dbt
DB_NAME := sa_electricity_grid_platform
AIRFLOW_VENV := .venv-airflow

.PHONY: help setup db backfill ingest load dbt train predict pipeline api frontend \
        test lint format airflow-setup airflow-test clean

help:  ## Show this help
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "  %-15s %s\n", $$1, $$2}'

setup:  ## Create the Python venv and install the front end
	uv venv --python 3.12 .venv
	uv pip install --python $(PYTHON) -e ".[dev,dbt]"
	cd frontend && npm ci

db:  ## Create the local PostgreSQL database (safe to re-run)
	psql -d postgres -tc "select 1 from pg_database where datname = '$(DB_NAME)'" | grep -q 1 \
		|| createdb $(DB_NAME)

backfill:  ## Download every archived Eskom snapshot (one-off, ~30 minutes)
	$(PYTHON) -m gridplatform.cli ingest --backfill

ingest:  ## Download the latest Eskom snapshot of each dataset
	$(PYTHON) -m gridplatform.cli ingest

load: db  ## Load new raw files into PostgreSQL (raw schema)
	$(PYTHON) -m gridplatform.cli load

dbt:  ## Build and test the dbt models
	cd dbt && "$(DBT)" build --profiles-dir .

train:  ## Train and evaluate the models; writes reports/model_evaluation.md
	$(PYTHON) -m gridplatform.cli train

predict:  ## Forecast tomorrow and save it to the ml schema
	$(PYTHON) -m gridplatform.cli predict

pipeline: ingest load dbt predict  ## What the daily Airflow DAG does, run by hand

api:  ## Run the FastAPI server on http://localhost:8000 (docs at /docs)
	.venv/bin/uvicorn gridplatform.api.main:app --reload --port 8000

frontend:  ## Run the React front end on http://localhost:5173
	cd frontend && npm run dev

test:  ## Run Python and front-end tests
	.venv/bin/pytest
	cd frontend && npm test

lint:  ## Check formatting and lint rules
	.venv/bin/ruff check src tests airflow
	.venv/bin/ruff format --check src tests airflow
	cd frontend && npm run format:check && npm run typecheck

format:  ## Auto-format Python and TypeScript
	.venv/bin/ruff check --fix src tests airflow
	.venv/bin/ruff format src tests airflow
	cd frontend && npm run format

airflow-setup:  ## Create a separate venv with Airflow (it pins many libraries)
	uv venv --python 3.12 $(AIRFLOW_VENV)
	uv pip install --python $(AIRFLOW_VENV)/bin/python --only-binary :all: -r airflow/requirements.txt
	uv pip install --python $(AIRFLOW_VENV)/bin/python -e ".[dbt]" pytest==9.2.0

airflow-test:  ## Run the whole daily DAG once, locally, with `airflow dags test`
	AIRFLOW_HOME="$(CURDIR)/.airflow" AIRFLOW__CORE__DAGS_FOLDER="$(CURDIR)/airflow/dags" \
	AIRFLOW__CORE__LOAD_EXAMPLES=False PATH="$(CURDIR)/$(AIRFLOW_VENV)/bin:$$PATH" \
	sh -c 'airflow db migrate && airflow dags test eskom_grid_daily'

clean:  ## Remove build output (keeps downloaded data)
	rm -rf dbt/target dbt/logs frontend/dist .pytest_cache .ruff_cache
