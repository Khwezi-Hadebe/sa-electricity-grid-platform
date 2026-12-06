// Power Query (M) for the three tables the report uses.
// In Power BI Desktop: Home > Transform data > New Source > Blank Query > Advanced Editor,
// paste one query per table, and name the query as in the comment above it.
//
// Two parameters (Home > Manage Parameters):
//   PgServer   = "localhost:5432"                 (text)
//   PgDatabase = "sa_electricity_grid_platform"   (text)
// For Snowflake instead, swap the Source step for the commented Snowflake line.

// ---- Query name: dim_date ---------------------------------------------------
let
    Source = PostgreSQL.Database(PgServer, PgDatabase),
    // Source = Snowflake.Databases("<account>.snowflakecomputing.com", "GRID_WH"){[Name = "GRID"]}[Data],
    Table = Source{[Schema = "analytics", Item = "dim_date"]}[Data],
    Typed = Table.TransformColumnTypes(
        Table,
        {
            {"date_day", type date},
            {"calendar_year", Int64.Type},
            {"month_number", Int64.Type},
            {"day_of_week", Int64.Type},
            {"is_weekend", type logical},
            {"is_public_holiday", type logical},
            {"eskom_financial_year", Int64.Type}
        }
    ),
    WithMonthName = Table.AddColumn(Typed, "month_name", each Date.ToText([date_day], "MMM"), type text),
    WithDayName = Table.AddColumn(WithMonthName, "day_name", each Date.DayOfWeekName([date_day]), type text)
in
    WithDayName

// ---- Query name: fct_grid_daily ---------------------------------------------
let
    Source = PostgreSQL.Database(PgServer, PgDatabase),
    Table = Source{[Schema = "analytics", Item = "fct_grid_daily"]}[Data],
    Typed = Table.TransformColumnTypes(
        Table,
        {
            {"date_day", type date},
            {"had_load_shedding", type logical},
            {"load_shedding_hours", Int64.Type},
            {"max_estimated_stage", Int64.Type},
            {"hours_with_supply", Int64.Type}
        }
    ),
    // Only days with a full day of supply data can say whether load-shedding happened
    WithCompleteFlag = Table.AddColumn(
        Typed, "is_complete_supply_day", each [hours_with_supply] = 24, type logical
    )
in
    WithCompleteFlag

// ---- Query name: fct_grid_hourly --------------------------------------------
let
    Source = PostgreSQL.Database(PgServer, PgDatabase),
    Table = Source{[Schema = "analytics", Item = "fct_grid_hourly"]}[Data],
    Typed = Table.TransformColumnTypes(
        Table,
        {
            {"hour_start", type datetime},
            {"date_day", type date},
            {"hour_of_day", Int64.Type},
            {"is_load_shedding", type logical},
            {"estimated_stage", Int64.Type}
        }
    )
in
    Typed
