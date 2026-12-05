// =====================================================================
// Power Query (M) - Parameter + helper function
// Create each block below as its own query (Home > New Source > Blank Query >
// Advanced Editor) and give it the name shown in the header comment.
// =====================================================================

// ---------------------------------------------------------------------
// Query name: DataFolder        (Manage Parameters > New Parameter, type Text)
// Point it at the repo's data/clean/ folder, ending with a backslash.
// ---------------------------------------------------------------------
"C:\Projects\supply-chain-analytics\data\clean\" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]


// ---------------------------------------------------------------------
// Query name: RawFolder         (parameter, points at data/raw/)
// ---------------------------------------------------------------------
"C:\Projects\supply-chain-analytics\data\raw\" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]


// ---------------------------------------------------------------------
// Query name: fnLoadCsv
// Loads one clean CSV and applies types with the en-US culture, so that
// decimals are read correctly on a PC with German regional settings.
//   fileName : "fact_sales.csv"
//   types    : list of {column, type} pairs
// ---------------------------------------------------------------------
(fileName as text, types as list) as table =>
let
    Source   = Csv.Document(
                   File.Contents(DataFolder & fileName),
                   [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    // empty strings -> null before typing (open POs, cancelled lines ...)
    Nulls    = Table.ReplaceValue(Promoted, "", null, Replacer.ReplaceValue, Table.ColumnNames(Promoted)),
    Typed    = Table.TransformColumnTypes(Nulls, types, "en-US")
in
    Typed
