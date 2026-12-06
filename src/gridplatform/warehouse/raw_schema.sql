-- Raw layer of the local PostgreSQL warehouse.
-- The Snowflake equivalent lives in snowflake/02_raw_tables.sql.

create schema if not exists raw;

-- One row per (snapshot, hour, metric). Snapshots overlap in time on purpose:
-- dbt's staging models pick the latest published value for each hour.
create table if not exists raw.eskom_observations (
    dataset      text             not null,
    snapshot_id  text             not null,
    published_at timestamp        not null,  -- when Eskom published the snapshot (SAST)
    hour_start   timestamp        not null,  -- hour beginning, SAST (South Africa has no DST)
    metric       text             not null,
    value        double precision not null
);

create index if not exists eskom_observations_lookup
    on raw.eskom_observations (dataset, metric, hour_start);
create index if not exists eskom_observations_snapshot
    on raw.eskom_observations (snapshot_id);

create table if not exists raw.load_log (
    snapshot_id text primary key,
    dataset     text,
    status      text        not null,  -- 'loaded' or 'rejected'
    row_count   integer     not null,
    error       text,                  -- why a snapshot was rejected
    loaded_at   timestamptz not null default now()
);
