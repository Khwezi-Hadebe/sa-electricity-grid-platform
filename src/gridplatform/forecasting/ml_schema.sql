-- Forecast outputs, written by the daily batch prediction and read by the API.

create schema if not exists ml;

create table if not exists ml.daily_forecast (
    forecast_date             date primary key,
    load_shedding_probability double precision not null,
    will_load_shed            boolean          not null,
    peak_demand_mw            double precision not null,
    latest_data_hour          timestamp        not null,  -- newest actual demand used
    model_trained_at          timestamptz      not null,
    generated_at              timestamptz      not null default now()
);

create table if not exists ml.hourly_demand_forecast (
    forecast_date date             not null references ml.daily_forecast (forecast_date),
    hour_start    timestamp        not null,
    demand_mw     double precision not null,
    primary key (forecast_date, hour_start)
);
