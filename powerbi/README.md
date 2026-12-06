# Power BI report: Grid Demand & Outages

This is the data analyst part of the platform. A `.pbix` file can't be produced from
code, so this folder holds everything needed to build it in about an hour:

- `power_query.m`: the three queries (PostgreSQL locally; a Snowflake line is included)
- `measures.dax`: every measure the report uses
- this guide: data model, page-by-page layout and the screenshots to capture

The report reads only the dbt marts in the `analytics` schema. No business logic
lives in Power BI that isn't also in dbt, apart from presentation measures.

## 1. Connect

1. Run the pipeline first (`make pipeline` from the repository root) so the marts exist.
2. Power BI Desktop (Windows) > Get data > PostgreSQL database.
   Server `localhost:5432`, database `sa_electricity_grid_platform`, Import mode.
   Power BI Desktop needs the Npgsql provider for PostgreSQL; recent versions ship it.
   If PostgreSQL runs on a Mac and Power BI on a Windows machine or VM, use the Mac's
   IP address and allow it in `pg_hba.conf`.
3. Create the parameters `PgServer` and `PgDatabase`, then paste the queries from
   `power_query.m` (Advanced Editor), one per table, named `dim_date`,
   `fct_grid_daily` and `fct_grid_hourly`.

## 2. Data model

A star schema with one date dimension and two fact tables at different grains:

```
dim_date (1) ──< fct_grid_daily  (date_day, one row per day)
dim_date (1) ──< fct_grid_hourly (date_day, one row per hour)
```

| Table | Grain | Key columns |
|---|---|---|
| `dim_date` | day | `date_day`, `eskom_financial_year`, `season`, `is_public_holiday`, `day_name` |
| `fct_grid_daily` | day | `peak_residual_demand_mw`, `load_shedding_hours`, `had_load_shedding`, `avg_unplanned_outage_mw`, `max_estimated_stage` |
| `fct_grid_hourly` | hour | `residual_demand_mw`, `eskom_residual_forecast_mw`, `load_shed_mw`, `unplanned_outage_mw`, generation by source |

Model settings:

- Relationships: single direction, `dim_date[date_day]` to each fact's `date_day`.
- Mark `dim_date` as a date table on `date_day`.
- Sort `dim_date[month_name]` by `month_number` and `day_name` by `day_of_week`.
- Hide the fact tables' `date_day` columns so slicing always goes through `dim_date`.
- Add the measures from `measures.dax` to a `_Measures` table.

Watch out for: the portal archive has gaps (see the main README). The date axis
will show empty stretches in 2023-2024. That is real missing data, not zero load-shedding.
Every page carries the `Coverage Note` measure in its subtitle for that reason.

## 3. Pages

Colours: one accent colour for demand (blue), and one for load-shedding (dark red).
Don't use red and green together to mean bad and good. No dual-axis charts: where two
measures share a page, they get two visuals.

### Page 1: Overview

Question: how bad was load-shedding, and how has it changed?

- Card row: `Load-shedding Day Rate FY2023`, `Load-shedding Day Rate FY2026`,
  `Avg Unplanned Outage GW`, `Highest Stage`.
- Clustered column: `Load-shedding Hours` by `dim_date[calendar_year]` and `month_name`.
- Line: `Avg Unplanned Outage GW` by month (a separate visual under the columns, same x-axis).
- Text box subtitle: `Coverage Note`.
- Slicer: `dim_date[eskom_financial_year]` (tile style).

### Page 2: When does load-shedding hit?

- Column chart: average `fct_grid_hourly[load_shed_mw]` by `hour_of_day` (filter years 2022-2023).
  Expect the evening peak (16:00-22:00) to be the worst.
- Matrix heatmap: rows `day_name`, columns `hour_of_day`, values `Load-shedding Hours`
  (conditional formatting: one-hue background scale).
- Card: `Avg Load-shedding Hours per Day`.

### Page 3: Demand

- Line: `fct_grid_hourly[residual_demand_mw]` and `eskom_residual_forecast_mw` by `hour_start`
  (two series on one axis; same unit). Default the date slicer to the last 14 days.
- Card: `Eskom Forecast MAPE`.
- Column: `Avg Daily Peak MW` by `season`.
- Bar: `Avg Daily Peak MW` for public holidays vs normal weekdays (`is_public_holiday`).

### Page 4: Supply and breakdowns

- Scatter: x `avg_unplanned_outage_mw`, y `load_shedding_hours`, one dot per day
  (details `date_day`), legend `eskom_financial_year`. Shows the link between
  breakdowns and load-shedding (r = 0.76 in this data).
- Stacked area: generation by source per day (coal, nuclear, imports, diesel & gas,
  hydro, wind, solar, other renewables) from `fct_grid_hourly`.
- Card: `Diesel and Gas GWh`, `Renewables Share`.

### Page 5: Data coverage (for honesty)

- Column: `Days With Data` and `Complete Supply Days` by month.
- Text: one paragraph explaining the rolling-window source and rejected snapshots.

## 4. Publish (optional, needs a Power BI account)

Publish to a workspace in the Power BI service, then set up a scheduled refresh through
an on-premises data gateway (for local PostgreSQL) or directly (for Snowflake).
This needs a work or school account; see `NEXT_STEPS.md`.

## 5. Screenshots to capture

Save these in `docs/screenshots/` with exactly these names (the main README links to them):

| File | What it shows |
|---|---|
| `powerbi_overview.png` | Page 1 with all years selected |
| `powerbi_when.png` | Page 2, the hour-of-day chart and heatmap |
| `powerbi_demand.png` | Page 3 with the last 14 days |
| `powerbi_supply.png` | Page 4, the breakdowns scatter |
| `powerbi_model.png` | Model view showing the star schema |
