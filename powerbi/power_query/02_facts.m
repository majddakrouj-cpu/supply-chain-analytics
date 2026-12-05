// =====================================================================
// Power Query (M) - Fact tables
// =====================================================================

// ---------------------------------------------------------------------
// Query name: Sales          (~155k rows, order-line grain)
// ---------------------------------------------------------------------
let
    Source = fnLoadCsv("fact_sales.csv", {
        {"order_id", type text}, {"line_no", Int64.Type}, {"order_date_key", Int64.Type},
        {"customer_id", type text}, {"product_id", type text}, {"warehouse_id", type text},
        {"status", type text}, {"quantity", Int64.Type}, {"unit_price", Currency.Type},
        {"discount_pct", type number}, {"unit_cost", Currency.Type},
        {"gross_revenue", Currency.Type}, {"net_revenue", Currency.Type},
        {"cogs", Currency.Type}, {"gross_profit", Currency.Type},
        {"requested_date", type date}, {"ship_date", type date},
        {"days_late", Int64.Type}, {"on_time_flag", Int64.Type}}),
    // the line-level unit columns are not needed for reporting -> smaller model
    Removed = Table.RemoveColumns(Source, {"unit_price", "unit_cost"})
in
    Removed


// ---------------------------------------------------------------------
// Query name: Purchase Orders
// ---------------------------------------------------------------------
let
    Source = fnLoadCsv("fact_purchase_order.csv", {
        {"po_number", type text}, {"po_date_key", Int64.Type}, {"supplier_id", type text},
        {"product_id", type text}, {"qty_ordered", Int64.Type}, {"qty_received", Int64.Type},
        {"qty_defective", Int64.Type}, {"unit_cost", Currency.Type}, {"po_value", Currency.Type},
        {"promised_date", type date}, {"delivery_date", type date}, {"days_late", Int64.Type},
        {"on_time_flag", Int64.Type}, {"in_full_flag", Int64.Type}, {"is_open", Int64.Type}}),
    AddOTIF = Table.AddColumn(Source, "otif_flag",
        each if [is_open] = 1 then null else [on_time_flag] * [in_full_flag], Int64.Type),
    AddDelayBucket = Table.AddColumn(AddOTIF, "delay_bucket", each
        if [days_late] = null then "Open"
        else if [days_late] <= 0 then "On time"
        else if [days_late] <= 3 then "1-3 days late"
        else if [days_late] <= 7 then "4-7 days late"
        else if [days_late] <= 14 then "8-14 days late"
        else "> 14 days late", type text)
in
    AddDelayBucket


// ---------------------------------------------------------------------
// Query name: Inventory      (monthly snapshot - semi-additive!)
// ---------------------------------------------------------------------
let
    Source = fnLoadCsv("fact_inventory_snapshot.csv", {
        {"snapshot_date_key", Int64.Type}, {"product_id", type text}, {"warehouse_id", type text},
        {"on_hand_qty", Int64.Type}, {"stock_value", Currency.Type}, {"stockout_flag", Int64.Type}})
in
    Source


// ---------------------------------------------------------------------
// Query name: Production     (one row per machine, day and shift)
// ---------------------------------------------------------------------
let
    Source = fnLoadCsv("fact_production_shift.csv", {
        {"machine_id", type text}, {"prod_date_key", Int64.Type}, {"shift", Int64.Type},
        {"planned_min", Int64.Type}, {"downtime_min", Int64.Type}, {"run_min", Int64.Type},
        {"units_produced", Int64.Type}, {"units_scrap", Int64.Type}, {"units_good", Int64.Type},
        {"ideal_cycle_sec", Int64.Type}}),
    // ideal minutes = time the good units would need at ideal speed (OEE numerator)
    AddIdealGood = Table.AddColumn(Source, "ideal_min_good",
        each [units_good] * [ideal_cycle_sec] / 60, type number),
    AddIdealAll = Table.AddColumn(AddIdealGood, "ideal_min_all",
        each [units_produced] * [ideal_cycle_sec] / 60, type number)
in
    AddIdealAll


// ---------------------------------------------------------------------
// Query name: Downtime
// ---------------------------------------------------------------------
let
    Source = fnLoadCsv("fact_downtime_event.csv", {
        {"event_id", type text}, {"machine_id", type text}, {"event_date_key", Int64.Type},
        {"shift", Int64.Type}, {"reason", type text}, {"reason_group", type text},
        {"duration_min", Int64.Type}})
in
    Source
