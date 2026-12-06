# Cloud set-up: S3 and Snowflake

Everything in this project runs locally without any cloud account. This page is for
running the cloud version of the data engineering path:

```
Airflow -> S3 (raw CSVs) -> Snowflake (COPY INTO) -> dbt (Snowflake target)
```

None of these steps has been run from this repository yet. They are written from the
AWS and Snowflake documentation and need checking against a real account.
Costs: an S3 bucket with a few hundred MB is cents per month. A Snowflake trial
includes free credits; the warehouse in `01_setup.sql` is X-Small with a 60-second
auto-suspend.

## 1. S3 bucket (AWS)

1. Create a bucket in `af-south-1` (Cape Town), e.g. `<your-name>-sa-grid-raw`.
   Keep "Block all public access" on.
2. Create an IAM user or role for Airflow with only `s3:PutObject`, `s3:GetObject`
   and `s3:ListBucket` on that bucket.
3. Locally: `aws configure --profile grid` and put `S3_BUCKET` and `AWS_PROFILE=grid`
   in `.env`. Then `make ingest` writes to both `data/raw` and
   `s3://<bucket>/raw/eskom/<dataset>/published_date=YYYY-MM-DD/<snapshot>.csv`.
4. To upload the existing backfill once: `aws s3 sync data/raw s3://<bucket>/raw/eskom --profile grid`.

## 2. Snowflake access to S3

Snowflake reads the bucket through a storage integration, so no AWS keys are stored
in Snowflake.

1. In AWS IAM, create a role (e.g. `snowflake-grid-read`) with a policy allowing
   `s3:GetObject`, `s3:GetObjectVersion` and `s3:ListBucket` on the bucket.
   Use a placeholder trust policy for now.
2. In `snowflake/01_setup.sql` replace `<AWS_ROLE_ARN>` and `<S3_BUCKET>` and run the
   file in a Snowflake worksheet.
3. Run `desc integration eskom_s3;` and copy `STORAGE_AWS_IAM_USER_ARN` and
   `STORAGE_AWS_EXTERNAL_ID` into the IAM role's trust policy.
4. Check: `list @grid.raw.eskom_stage;` should list the CSV files.

## 3. Load and model

1. Run `snowflake/02_copy_into.sql`, then `snowflake/03_observations_view.sql`.
2. Create a Snowflake user for dbt with role `TRANSFORMER`, and fill the `SNOWFLAKE_*`
   variables in `.env`.
3. `uv pip install --python .venv/bin/python -e ".[snowflake]"`
4. `cd dbt && DBT_TARGET=snowflake ../.venv/bin/dbt build --profiles-dir .`

The dbt models are the same for both warehouses. The only warehouse-specific SQL is
the `day_of_week_iso` macro, which dispatches to `extract(isodow ...)` in PostgreSQL
and `dayofweekiso(...)` in Snowflake.

## 4. Airflow against Snowflake

Set `WAREHOUSE=snowflake` and `DBT_TARGET=snowflake` (plus the `SNOWFLAKE_*` and AWS
variables) in the Airflow environment. The `load_warehouse` task then runs
`02_copy_into.sql` instead of the local loader.

Known differences from the local path:

- Snowflake's `ON_ERROR = SKIP_FILE` skips malformed files, like the local loader.
  The local loader can also read the semicolon-separated 2022 files; the Snowflake
  file format can't, so those few files are skipped there. A second file format with
  `field_delimiter = ';'` would fix this.
- The predict step still writes forecasts to PostgreSQL (`ml` schema), which the API reads.
