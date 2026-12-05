// =====================================================================
// Power Query (M) - Dimension tables
// One query per block; the query name is in the header comment.
// =====================================================================

// ---------------------------------------------------------------------
// Query name: Date
// After loading: Table tools > Mark as date table > column "date"
// ---------------------------------------------------------------------
let
    Source = fnLoadCsv("dim_date.csv", {
        {"date_key", Int64.Type}, {"date", type date}, {"year", Int64.Type},
        {"quarter", Int64.Type}, {"month", Int64.Type}, {"month_name", type text},
        {"year_month", type text}, {"iso_week", Int64.Type}, {"weekday", Int64.Type},
        {"weekday_name", type text}, {"is_working_day", Int64.Type}}),
    AddQuarterLabel = Table.AddColumn(Source, "year_quarter",
        each Text.From([year]) & "-Q" & Text.From([quarter]), type text),
    AddHalf = Table.AddColumn(AddQuarterLabel, "year_half",
        each Text.From([year]) & "-H" & (if [month] <= 6 then "1" else "2"), type text),
    AddMonthStart = Table.AddColumn(AddHalf, "month_start", each Date.StartOfMonth([date]), type date)
in
    AddMonthStart


// ---------------------------------------------------------------------
// Query name: Product
// ---------------------------------------------------------------------
let
    Source = fnLoadCsv("dim_product.csv", {
        {"product_id", type text}, {"product_name", type text}, {"category", type text},
        {"unit_cost", Currency.Type}, {"list_price", Currency.Type}, {"supplier_id", type text},
        {"lead_time_days", Int64.Type}, {"launch_date", type date},
        {"discontinued_date", type date}, {"status", type text}}),
    AddMargin = Table.AddColumn(Source, "list_margin_pct",
        each ([list_price] - [unit_cost]) / [list_price], Percentage.Type)
in
    AddMargin


// ---------------------------------------------------------------------
// Query name: Customer
// ---------------------------------------------------------------------
let
    Source = fnLoadCsv("dim_customer.csv", {
        {"customer_id", type text}, {"customer_name", type text}, {"segment", type text},
        {"country", type text}, {"city", type text}, {"sales_region", type text},
        {"first_order_date", type date}}),
    // full country name for the map visual
    CountryName = Table.AddColumn(Source, "country_name", each
        Record.FieldOrDefault([DE = "Germany", AT = "Austria", CH = "Switzerland", PL = "Poland",
            CZ = "Czechia", NL = "Netherlands", FR = "France", IT = "Italy"], [country], [country]),
        type text)
in
    CountryName


// ---------------------------------------------------------------------
// Query name: Supplier
// ---------------------------------------------------------------------
let
    Source = fnLoadCsv("dim_supplier.csv", {
        {"supplier_id", type text}, {"supplier_name", type text}, {"country", type text}})
in
    Source


// ---------------------------------------------------------------------
// Query name: Warehouse
// ---------------------------------------------------------------------
let
    Source = fnLoadCsv("dim_warehouse.csv", {
        {"warehouse_id", type text}, {"warehouse_name", type text}, {"city", type text}})
in
    Source


// ---------------------------------------------------------------------
// Query name: Machine
// ---------------------------------------------------------------------
let
    Source = fnLoadCsv("dim_machine.csv", {
        {"machine_id", type text}, {"machine_type", type text}, {"hall", type text},
        {"ideal_cycle_sec", Int64.Type}, {"commissioned", Int64.Type}}),
    AddAge = Table.AddColumn(Source, "age_years", each 2025 - [commissioned], Int64.Type)
in
    AddAge
