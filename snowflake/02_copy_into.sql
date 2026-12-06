-- Daily load: copy new files from the S3 stage into the landing tables.
-- Run by the Airflow DAG (gridplatform.warehouse.snowflake_loader) when WAREHOUSE=snowflake.
-- COPY INTO keeps 64 days of load history per table, so files are never loaded twice.
-- ON_ERROR = SKIP_FILE rejects malformed files (e.g. comma decimal separators),
-- the same rule the local loader applies. Check rejects with VALIDATE / COPY_HISTORY.

use schema grid.raw;

copy into station_build_up_landing
    from @eskom_stage/station_build_up/
    file_format = (format_name = 'eskom_csv')
    match_by_column_name = case_insensitive
    include_metadata = (source_file = metadata$filename)
    on_error = 'SKIP_FILE';

copy into system_demand_landing
    from @eskom_stage/system_demand/
    file_format = (format_name = 'eskom_csv')
    match_by_column_name = case_insensitive
    include_metadata = (source_file = metadata$filename)
    on_error = 'SKIP_FILE';

copy into unplanned_outages_landing
    from @eskom_stage/unplanned_outages/
    file_format = (format_name = 'eskom_csv')
    match_by_column_name = case_insensitive
    include_metadata = (source_file = metadata$filename)
    on_error = 'SKIP_FILE';
