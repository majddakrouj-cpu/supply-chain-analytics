"""
ETL pipeline: raw ERP / WMS / MES / Finance extracts  ->  clean star schema.

Outputs
  data/clean/*.csv            (one file per table, Power BI source)
  data/warehouse.db           (SQLite star schema, see sql/01_schema.sql)
  docs/data_quality_report.md (what was found and fixed)

Run:  python etl/etl_pipeline.py
"""
from pathlib import Path
import sqlite3
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, CLEAN = ROOT / "data" / "raw", ROOT / "data" / "clean"
CLEAN.mkdir(parents=True, exist_ok=True)
DB = ROOT / "data" / "warehouse.db"
dq = []  # data-quality log lines


def log(check, n, action):
    dq.append((check, n, action))
    print(f"  [DQ] {check}: {n:,} -> {action}")


def date_key(s: pd.Series) -> pd.Series:
    return s.dt.strftime("%Y%m%d").astype("Int64")


# ----------------------------------------------------------------- EXTRACT
print("Extract ...")
sales_raw = pd.read_csv(RAW / "erp_sales_order_lines.csv", sep=";", dtype=str, keep_default_na=False)
products = pd.read_excel(RAW / "erp_product_master.xlsx")
customers = pd.read_csv(RAW / "crm_customers.csv")
suppliers = pd.read_csv(RAW / "erp_suppliers.csv")
po = pd.read_csv(RAW / "erp_purchase_orders.csv")
inv = pd.read_csv(RAW / "wms_inventory_snapshots.csv")
shifts = pd.read_csv(RAW / "mes_shift_log.csv")
dt = pd.read_csv(RAW / "mes_downtime_events.csv")
machines = pd.read_csv(RAW / "mes_machines.csv")
targets_wide = pd.read_excel(RAW / "finance_sales_targets.xlsx", skiprows=2)
print(f"  sales lines raw: {len(sales_raw):,}")

# --------------------------------------------------------------- TRANSFORM
print("Transform sales ...")
s = sales_raw.copy()
n0 = len(s)
s = s.drop_duplicates()
log("Exact duplicate sales lines (double ERP export)", n0 - len(s), "removed")

dup_key = s.duplicated(["OrderID", "LineNo"]).sum()
log("Remaining duplicate OrderID+LineNo keys", dup_key, "kept first" if dup_key else "none")
s = s.drop_duplicates(["OrderID", "LineNo"])

# Customer IDs: trim + upper
bad_id = (s.CustomerID != s.CustomerID.str.strip().str.upper()).sum()
s["CustomerID"] = s.CustomerID.str.strip().str.upper()
log("Customer IDs with wrong case / trailing spaces", bad_id, "trimmed and upper-cased")

# Mixed date formats: ISO (yyyy-mm-dd) and German (dd.mm.yyyy)
german = s.OrderDate.str.contains(r"^\d{2}\.\d{2}\.\d{4}$", regex=True)
od = pd.to_datetime(s.OrderDate.where(~german), format="%Y-%m-%d", errors="coerce")
od = od.fillna(pd.to_datetime(s.OrderDate.where(german), format="%d.%m.%Y", errors="coerce"))
log("Order dates in German format dd.mm.yyyy", int(german.sum()), "parsed to ISO date")
assert od.notna().all(), "unparsed order dates"
s["OrderDate"] = od
s["RequestedDate"] = pd.to_datetime(s.RequestedDate, errors="coerce")
s["ShipDate"] = pd.to_datetime(s.ShipDate.replace("", np.nan), errors="coerce")

# German decimal commas "1.234,50" -> 1234.50
de = s.UnitPrice.str.contains(",", regex=False)
s.loc[de, "UnitPrice"] = s.loc[de, "UnitPrice"].str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
log("Unit prices with German decimal comma", int(de.sum()), "converted to numeric")
for col in ["UnitPrice", "DiscountPct", "UnitCost"]:
    s[col] = pd.to_numeric(s[col])
s["Quantity"] = pd.to_numeric(s.Quantity).astype(int)
s["LineNo"] = s.LineNo.astype(int)

# Status spelling
bad_status = (~s.Status.isin(["Delivered", "Cancelled", "Returned"])).sum()
s["Status"] = s.Status.str.strip().str.title()
log("Status values in inconsistent case", int(bad_status), "normalised to Title case")

# Missing warehouse -> infer from the customer's most frequent warehouse
miss_wh = (s.Warehouse.str.strip() == "")
s.loc[miss_wh, "Warehouse"] = np.nan
mode_wh = s.dropna(subset=["Warehouse"]).groupby("CustomerID").Warehouse.agg(lambda x: x.mode().iat[0])
s["Warehouse"] = s.Warehouse.fillna(s.CustomerID.map(mode_wh)).fillna("WH-DRS")
log("Sales lines without warehouse", int(miss_wh.sum()), "imputed from customer's main warehouse")

# Referential integrity
orphan_c = (~s.CustomerID.isin(customers.customer_id)).sum()
orphan_p = (~s.ProductID.isin(products.product_id)).sum()
log("Sales lines with unknown customer", int(orphan_c), "checked")
log("Sales lines with unknown product", int(orphan_p), "checked")

# Derived measures
s["gross_revenue"] = (s.Quantity * s.UnitPrice).round(2)
s["net_revenue"] = (s.gross_revenue * (1 - s.DiscountPct)).round(2)
s["cogs"] = (s.Quantity * s.UnitCost).round(2)
cancel = s.Status == "Cancelled"
s.loc[cancel, ["gross_revenue", "net_revenue", "cogs"]] = 0.0
s["gross_profit"] = (s.net_revenue - s.cogs).round(2)
s["days_late"] = (s.ShipDate - s.RequestedDate).dt.days
s["on_time_flag"] = np.where(s.ShipDate.isna(), np.nan, (s.days_late <= 0).astype(float))

fact_sales = pd.DataFrame({
    "order_id": s.OrderID, "line_no": s.LineNo, "order_date_key": date_key(s.OrderDate),
    "customer_id": s.CustomerID, "product_id": s.ProductID, "warehouse_id": s.Warehouse,
    "status": s.Status, "quantity": s.Quantity, "unit_price": s.UnitPrice,
    "discount_pct": s.DiscountPct, "unit_cost": s.UnitCost,
    "gross_revenue": s.gross_revenue, "net_revenue": s.net_revenue, "cogs": s.cogs,
    "gross_profit": s.gross_profit,
    "requested_date": s.RequestedDate.dt.date, "ship_date": s.ShipDate.dt.date,
    "days_late": s.days_late.astype("Int64"), "on_time_flag": pd.array(s.on_time_flag, dtype="Int64"),
}).sort_values(["order_date_key", "order_id", "line_no"])

# ------------------------------------------------------------ dimensions
print("Transform dimensions ...")
dates = pd.date_range("2023-01-01", "2025-12-31", freq="D")
dim_date = pd.DataFrame({
    "date_key": date_key(pd.Series(dates)), "date": dates.date,
    "year": dates.year, "quarter": dates.quarter, "month": dates.month,
    "month_name": dates.strftime("%b"), "year_month": dates.strftime("%Y-%m"),
    "iso_week": dates.isocalendar().week.values.astype(int), "weekday": dates.dayofweek + 1,
    "weekday_name": dates.strftime("%a"),
    "is_working_day": (dates.dayofweek < 5).astype(int),
})

for c in ["launch_date", "discontinued_date"]:
    products[c] = pd.to_datetime(products[c]).dt.date
dim_product = products[["product_id", "product_name", "category", "unit_cost", "list_price",
                        "supplier_id", "lead_time_days", "launch_date", "discontinued_date", "status"]]
customers["first_order_date"] = pd.to_datetime(customers.first_order_date).dt.date
dim_customer = customers[["customer_id", "customer_name", "segment", "country", "city",
                          "sales_region", "first_order_date"]]
dim_supplier = suppliers[["supplier_id", "supplier_name", "country"]]
dim_warehouse = pd.DataFrame({
    "warehouse_id": ["WH-DRS", "WH-HAM", "WH-MUC"],
    "warehouse_name": ["Central Warehouse Dresden", "Hub Hamburg", "Hub München"],
    "city": ["Dresden", "Hamburg", "München"],
})
dim_machine = machines.copy()

# ------------------------------------------------------- purchase orders
print("Transform purchasing ...")
for c in ["PO_Date", "PromisedDate", "DeliveryDate"]:
    po[c] = pd.to_datetime(po[c])
po["days_late"] = (po.DeliveryDate - po.PromisedDate).dt.days
is_open = po.DeliveryDate.isna()
log("Purchase orders still open at 2025-12-31", int(is_open.sum()), "flagged is_open=1, excluded from OTIF")
fact_po = pd.DataFrame({
    "po_number": po.PO_Number, "po_date_key": date_key(po.PO_Date), "supplier_id": po.SupplierID,
    "product_id": po.ProductID, "qty_ordered": po.QtyOrdered, "qty_received": po.QtyReceived,
    "qty_defective": po.QtyDefective, "unit_cost": po.UnitCost,
    "po_value": (po.QtyOrdered * po.UnitCost).round(2),
    "promised_date": po.PromisedDate.dt.date, "delivery_date": po.DeliveryDate.dt.date,
    "days_late": po.days_late.astype("Int64"),
    "on_time_flag": pd.array(np.where(is_open, np.nan, (po.days_late <= 0)), dtype="Int64"),
    "in_full_flag": pd.array(np.where(is_open, np.nan, (po.QtyReceived >= po.QtyOrdered)), dtype="Int64"),
    "is_open": is_open.astype(int),
})

# ------------------------------------------------------------- inventory
inv["SnapshotDate"] = pd.to_datetime(inv.SnapshotDate)
inv = inv.merge(products[["product_id", "unit_cost"]], left_on="ProductID", right_on="product_id")
fact_inv = pd.DataFrame({
    "snapshot_date_key": date_key(inv.SnapshotDate), "product_id": inv.ProductID,
    "warehouse_id": inv.Warehouse, "on_hand_qty": inv.OnHandQty,
    "stock_value": (inv.OnHandQty * inv.unit_cost).round(2),
    "stockout_flag": inv.StockoutFlag.astype(int),
})

# ------------------------------------------------------------ production
print("Transform production ...")
shifts["ProdDate"] = pd.to_datetime(shifts.ProdDate)
shifts = shifts.merge(machines[["machine_id", "ideal_cycle_sec"]], left_on="MachineID", right_on="machine_id")
fact_shift = pd.DataFrame({
    "machine_id": shifts.MachineID, "prod_date_key": date_key(shifts.ProdDate), "shift": shifts.Shift,
    "planned_min": shifts.PlannedMin, "downtime_min": shifts.DowntimeMin,
    "run_min": shifts.PlannedMin - shifts.DowntimeMin,
    "units_produced": shifts.UnitsProduced, "units_scrap": shifts.UnitsScrap,
    "units_good": shifts.UnitsProduced - shifts.UnitsScrap, "ideal_cycle_sec": shifts.ideal_cycle_sec,
})
bad_dt = (fact_shift.downtime_min > fact_shift.planned_min).sum()
log("Shifts with downtime > planned time", int(bad_dt), "checked")

dt["EventDate"] = pd.to_datetime(dt.EventDate)
group = {"Mechanical failure": "Unplanned", "Electrical fault": "Unplanned",
         "Operator unavailable": "Unplanned", "Material shortage": "Supply",
         "Changeover": "Planned", "Planned maintenance": "Planned",
         "Quality inspection": "Planned", "Tooling change": "Planned"}
fact_dt = pd.DataFrame({
    "event_id": dt.EventID, "machine_id": dt.MachineID, "event_date_key": date_key(dt.EventDate),
    "shift": dt.Shift, "reason": dt.Reason, "reason_group": dt.Reason.map(group),
    "duration_min": dt.DurationMin,
})

# --------------------------------------------- targets: unpivot wide sheet
months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
t = targets_wide.melt(id_vars=["Sales Region", "Year"], value_vars=months,
                      var_name="Month", value_name="target_revenue")
t["month_date"] = pd.to_datetime(t.Year.astype(str) + "-" + t.Month + "-01", format="%Y-%b-%d")
fact_target = pd.DataFrame({"sales_region": t["Sales Region"], "month_date_key": date_key(t.month_date),
                            "target_revenue": t.target_revenue})
log("Target sheet cells unpivoted (wide -> long)", len(fact_target), "12 month columns -> rows")

# -------------------------------------------------------------------- LOAD
tables = {
    "dim_date": dim_date, "dim_product": dim_product, "dim_customer": dim_customer,
    "dim_supplier": dim_supplier, "dim_warehouse": dim_warehouse, "dim_machine": dim_machine,
    "fact_sales": fact_sales, "fact_purchase_order": fact_po, "fact_inventory_snapshot": fact_inv,
    "fact_production_shift": fact_shift, "fact_downtime_event": fact_dt,
    "fact_sales_target": fact_target,
}
print("Load ...")
for name, df in tables.items():
    df.to_csv(CLEAN / f"{name}.csv", index=False)
# security mapping for dynamic RLS (Power BI reads it from the clean folder)
(CLEAN / "region_access.csv").write_bytes((ROOT / "powerbi" / "security" / "region_access.csv").read_bytes())

if DB.exists():
    DB.unlink()
con = sqlite3.connect(DB)
con.executescript((ROOT / "sql" / "01_schema.sql").read_text(encoding="utf-8"))
for name, df in tables.items():
    df.to_sql(name, con, if_exists="append", index=False)
con.commit()
for name in tables:
    n = con.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
    assert n == len(tables[name]), name
    print(f"  {name:<26}{n:>9,} rows")
con.close()

# ------------------------------------------------------- DQ report (md)
rep = ["# Data Quality Report", "",
       "Generated automatically by `etl/etl_pipeline.py`.", "",
       f"Raw sales lines read: **{len(sales_raw):,}**  |  clean sales lines loaded: **{len(fact_sales):,}**", "",
       "| Check | Rows affected | Action |", "|---|---:|---|"]
rep += [f"| {c} | {n:,} | {a} |" for c, n, a in dq]
rep += ["", "## Row counts after load", "", "| Table | Rows |", "|---|---:|"]
rep += [f"| `{k}` | {len(v):,} |" for k, v in tables.items()]
(ROOT / "docs" / "data_quality_report.md").write_text("\n".join(rep) + "\n", encoding="utf-8")
print("Done.")
