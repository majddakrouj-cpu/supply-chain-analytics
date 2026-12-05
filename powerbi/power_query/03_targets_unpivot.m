// =====================================================================
// Power Query (M) - Sales targets straight from the Controlling Excel file
//
// This query deliberately reads the RAW, wide-format workbook (title row,
// blank row, one column per month) to show Power Query cleaning skills:
// skip rows -> promote headers -> unpivot -> build a date -> join key.
// =====================================================================

// ---------------------------------------------------------------------
// Query name: Targets
// ---------------------------------------------------------------------
let
    Source      = Excel.Workbook(File.Contents(RawFolder & "finance_sales_targets.xlsx"), null, true),
    Sheet       = Source{[Item = "Targets", Kind = "Sheet"]}[Data],
    SkipTitle   = Table.Skip(Sheet, 2),                                   // title + blank row
    Promoted    = Table.PromoteHeaders(SkipTitle, [PromoteAllScalars = true]),
    NoBlankRows = Table.SelectRows(Promoted, each [Sales Region] <> null and [Sales Region] <> ""),
    Unpivoted   = Table.UnpivotOtherColumns(NoBlankRows, {"Sales Region", "Year"}, "Month", "target_revenue"),
    MonthStart  = Table.AddColumn(Unpivoted, "month_start", each
                      Date.FromText("01 " & [Month] & " " & Text.From([Year]), [Culture = "en-US"]), type date),
    DateKey     = Table.AddColumn(MonthStart, "month_date_key", each
                      Date.Year([month_start]) * 10000 + Date.Month([month_start]) * 100 + 1, Int64.Type),
    Renamed     = Table.RenameColumns(DateKey, {{"Sales Region", "sales_region"}}),
    Typed       = Table.TransformColumnTypes(Renamed, {
                      {"sales_region", type text}, {"target_revenue", Currency.Type}}, "en-US"),
    Result      = Table.SelectColumns(Typed, {"sales_region", "month_date_key", "month_start", "target_revenue"})
in
    Result
