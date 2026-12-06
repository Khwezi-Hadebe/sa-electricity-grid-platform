-- Materialised as a table because three staging views read from it.
{{ config(materialized='table') }}

-- Snapshots overlap (each one is a rolling 7 or 14 day window), so the same
-- hour and metric appears many times. Keep the most recently published value:
-- Eskom revises recent hours, and the latest snapshot has the final figure.

with ranked as (
    select
        dataset,
        metric,
        hour_start,
        value,
        published_at,
        row_number() over (
            partition by dataset, metric, hour_start
            order by published_at desc, snapshot_id desc
        ) as recency_rank
    from {{ source('eskom', 'eskom_observations') }}
)

select
    dataset,
    metric,
    hour_start,
    value,
    published_at
from ranked
where recency_rank = 1
