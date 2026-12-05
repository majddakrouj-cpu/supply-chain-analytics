# Data Quality Report

Generated automatically by `etl/etl_pipeline.py`.

Raw sales lines read: **155,880**  |  clean sales lines loaded: **154,643**

| Check | Rows affected | Action |
|---|---:|---|
| Exact duplicate sales lines (double ERP export) | 1,237 | removed |
| Remaining duplicate OrderID+LineNo keys | 0 | none |
| Customer IDs with wrong case / trailing spaces | 6,258 | trimmed and upper-cased |
| Order dates in German format dd.mm.yyyy | 54,391 | parsed to ISO date |
| Unit prices with German decimal comma | 46,370 | converted to numeric |
| Status values in inconsistent case | 7,742 | normalised to Title case |
| Sales lines without warehouse | 1,628 | imputed from customer's main warehouse |
| Sales lines with unknown customer | 0 | checked |
| Sales lines with unknown product | 0 | checked |
| Purchase orders still open at 2025-12-31 | 49 | flagged is_open=1, excluded from OTIF |
| Shifts with downtime > planned time | 0 | checked |
| Target sheet cells unpivoted (wide -> long) | 252 | 12 month columns -> rows |

## Row counts after load

| Table | Rows |
|---|---:|
| `dim_date` | 1,096 |
| `dim_product` | 320 |
| `dim_customer` | 1,250 |
| `dim_supplier` | 35 |
| `dim_warehouse` | 3 |
| `dim_machine` | 12 |
| `fact_sales` | 154,643 |
| `fact_purchase_order` | 3,823 |
| `fact_inventory_snapshot` | 34,560 |
| `fact_production_shift` | 23,437 |
| `fact_downtime_event` | 29,889 |
| `fact_sales_target` | 252 |
