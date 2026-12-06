-- One-off Snowflake set-up for the SA Electricity Grid Platform.
-- Run as ACCOUNTADMIN (or a role with equivalent rights) in a Snowflake worksheet.
-- Replace the two <placeholders> first. Nothing here has been run against a real
-- account from this repository; see NEXT_STEPS.md.

use role accountadmin;

-- Compute: smallest size, suspends after 60 seconds idle to keep the trial cheap
create warehouse if not exists grid_wh
    warehouse_size = 'XSMALL' auto_suspend = 60 auto_resume = true initially_suspended = true;

create database if not exists grid;
create schema if not exists grid.raw;

-- Roles: the loader writes raw data, the transformer (dbt) builds models
create role if not exists loader;
create role if not exists transformer;
grant usage on warehouse grid_wh to role loader;
grant usage on warehouse grid_wh to role transformer;
grant usage, create schema on database grid to role transformer;
grant usage on schema grid.raw to role loader;
grant usage on schema grid.raw to role transformer;
grant select on future tables in schema grid.raw to role transformer;
grant select on future views in schema grid.raw to role transformer;

-- S3 access without keys in Snowflake: a storage integration with an IAM role.
-- After creating it, run DESC INTEGRATION and add Snowflake's IAM user and external
-- id to the trust policy of <AWS_ROLE_ARN> (see docs/snowflake_setup.md).
create storage integration if not exists eskom_s3
    type = external_stage
    storage_provider = 'S3'
    enabled = true
    storage_aws_role_arn = '<AWS_ROLE_ARN>'
    storage_allowed_locations = ('s3://<S3_BUCKET>/raw/eskom/');

use schema grid.raw;

create file format if not exists eskom_csv
    type = csv
    parse_header = true            -- lets COPY match columns by header name
    field_optionally_enclosed_by = '"'
    empty_field_as_null = true
    timestamp_format = 'YYYY-MM-DD HH24:MI:SS';

create stage if not exists eskom_stage
    storage_integration = eskom_s3
    url = 's3://<S3_BUCKET>/raw/eskom/'
    file_format = eskom_csv;

grant usage on stage eskom_stage to role loader;
grant usage on file format eskom_csv to role loader;

-- Landing tables: one per Eskom file, columns named exactly as in the CSV header.
create table if not exists station_build_up_landing (
    "Date_Time_Hour_Beginning" timestamp_ntz,
    "Thermal_Gen_Excl_Pumping_and_SCO" float,
    "Eskom_OCGT_SCO_Pumping" float,
    "Eskom_Gas_SCO_Pumping" float,
    "Hydro_Water_SCO_Pumping" float,
    "Pumped_Water_SCO_Pumping" float,
    "Thermal_Generation" float,
    "Nuclear_Generation" float,
    "International_Imports" float,
    "Eskom_OCGT_Generation" float,
    "Eskom_Gas_Generation" float,
    "Dispatchable_IPP_OCGT" float,
    "Hydro_Water_Generation" float,
    "Pumped_Water_Generation" float,
    "IOS_Excl_ILS_and_MLR" float,
    "ILS_Usage" float,
    "Manual_Load_Reduction_MLR" float,
    "Wind" float,
    "PV" float,
    "CSP" float,
    "Other_RE" float,
    source_file varchar,
    loaded_at timestamp_ltz default current_timestamp()
);

create table if not exists system_demand_landing (
    "DateTimeKey" timestamp_ntz,
    "Residual Forecast" float,
    "RSA Contracted Forecast" float,
    "Residual Demand" float,
    "RSA Contracted Demand" float,
    source_file varchar,
    loaded_at timestamp_ltz default current_timestamp()
);

create table if not exists unplanned_outages_landing (
    "DateTimeKey" timestamp_ntz,
    "Date Time Hour Beginning" timestamp_ntz,
    "Hourly UCLF+OCLF" float,
    source_file varchar,
    loaded_at timestamp_ltz default current_timestamp()
);

grant insert, select on all tables in schema grid.raw to role loader;
