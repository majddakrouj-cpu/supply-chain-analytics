// =====================================================================
// Power Query (M) - Region dimension (shared by Customer and Targets)
// and the security mapping table for dynamic Row-Level Security
// =====================================================================

// ---------------------------------------------------------------------
// Query name: Region
// Built from the distinct regions in Customer, so Targets and Sales can
// both be filtered by one region slicer (and by RLS).
// ---------------------------------------------------------------------
let
    Source   = Table.Distinct(Table.SelectColumns(Customer, {"sales_region"})),
    AddMarket = Table.AddColumn(Source, "market", each
        if Text.StartsWith([sales_region], "Germany") then "Domestic (DE)" else "Export", type text),
    Sorted   = Table.Sort(AddMarket, {{"sales_region", Order.Ascending}})
in
    Sorted


// ---------------------------------------------------------------------
// Query name: RegionAccess
// Which user may see which region (dynamic RLS). In a real company this
// would come from Entra ID (Azure AD) / an HR table. The ETL copies
// powerbi/security/region_access.csv into data/clean/. Replace the e-mails with real
// accounts before publishing.
// ---------------------------------------------------------------------
let
    Source = Csv.Document(File.Contents(DataFolder & "region_access.csv"),
                 [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"user_email", type text}, {"sales_region", type text}})
in
    Typed
