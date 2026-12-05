"""
Synthetic ERP / MES data generator for the fictional manufacturer
"Elbtal Antriebstechnik GmbH" (Dresden).

Produces deliberately *messy* raw extracts (mixed date formats, German decimal
commas, duplicates, inconsistent IDs, wide-format targets) so that the ETL and
Power Query steps have real cleaning work to do.

Business patterns embedded in the data (to be discovered by the analysis):
  * strong Pareto skew in product demand (ABC)
  * seasonality (Q1 peak, August and late-December dips) + yearly growth
  * one region falling behind its 2025 sales target
  * one supplier whose delivery reliability collapses in 2025
  * a CNC machine with rising breakdowns in H2 2025
  * discontinued products leaving dead stock in the warehouse

Run:  python etl/generate_data.py
"""
from pathlib import Path
import numpy as np
import pandas as pd

SEED = 42
rng = np.random.default_rng(SEED)
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

START, END = pd.Timestamp("2023-01-01"), pd.Timestamp("2025-12-31")

# ----------------------------------------------------------------------------
# Suppliers
# ----------------------------------------------------------------------------
sup_names = [
    "Kraus Gusswerke", "Sächsische Wälzlager", "Bauer Elektromotoren", "Lenz Präzisionsteile",
    "Hofmann Stahlhandel", "Polmet Sp. z o.o.", "Vogel Dichtungstechnik", "Brno Castings s.r.o.",
    "Neumann Kupferwerk", "Alpen Hydraulik AG", "Weber Schmiedetechnik", "Fischer Kunststoffe",
    "Zimmermann Elektronik", "Rhein Kugellager", "Schulz Getriebeteile", "Ostrava Steel a.s.",
    "Krüger Pumpentechnik", "Wolf Antriebselemente", "Becker Normteile", "Lombardi Fonderia",
    "Hahn Magnettechnik", "Schäfer Wickeltechnik", "Graz Präzision GmbH", "Koch Oberflächen",
    "Richter Gussteile", "Wroclaw Metal", "Klein Kupplungen", "Lang Lagertechnik",
    "Meyer Verpackung", "Huber Kabelwerk", "Dutch Drive Components", "Schwarz Federn",
    "Pilsen Machining", "Engel Sensorik", "Roth Werkzeugbau",
]
n_sup = len(sup_names)
sup_country = rng.choice(["DE", "DE", "DE", "PL", "CZ", "AT", "IT", "NL"], n_sup)
for i, nm in enumerate(sup_names):  # make country consistent with name where obvious
    if "Sp. z o.o." in nm or "Wroclaw" in nm: sup_country[i] = "PL"
    elif "s.r.o." in nm or "a.s." in nm or "Pilsen" in nm: sup_country[i] = "CZ"
    elif "AG" in nm and "Alpen" in nm or "Graz" in nm: sup_country[i] = "AT"
    elif "Fonderia" in nm: sup_country[i] = "IT"
    elif "Dutch" in nm: sup_country[i] = "NL"
suppliers = pd.DataFrame({
    "supplier_id": [f"SUP-{i+1:03d}" for i in range(n_sup)],
    "supplier_name": sup_names,
    "country": sup_country,
    "base_otd": np.clip(rng.normal(0.91, 0.04, n_sup), 0.78, 0.98),
    "base_defect": np.clip(rng.lognormal(np.log(0.012), 0.5, n_sup), 0.002, 0.05),
})
# Supplier with collapsing reliability in 2025
BAD_SUP = "SUP-001"            # Kraus Gusswerke
suppliers.loc[suppliers.supplier_id == BAD_SUP, ["base_otd", "base_defect"]] = [0.93, 0.010]
# Supplier with chronic quality issues
QUAL_SUP = "SUP-008"           # Brno Castings
suppliers.loc[suppliers.supplier_id == QUAL_SUP, "base_defect"] = 0.048

# ----------------------------------------------------------------------------
# Products
# ----------------------------------------------------------------------------
cats = {
    #  name               n   cost_lo cost_hi margin  qty_mean  lead
    "Gearboxes":        (45,  380,  2400, 0.34,   3,  45),
    "Electric Motors":  (55,  220,  1800, 0.29,   4,  35),
    "Pumps":            (40,  300,  2100, 0.36,   3,  40),
    "Bearings":         (70,    8,   140, 0.42,  40,  21),
    "Couplings":        (50,   25,   320, 0.38,  15,  28),
    "Spare Parts":      (60,    3,    90, 0.48,  60,  14),
}
cat_suppliers = {  # which suppliers can serve which category
    "Gearboxes": ["SUP-001", "SUP-011", "SUP-015", "SUP-008", "SUP-025"],
    "Electric Motors": ["SUP-003", "SUP-021", "SUP-022", "SUP-009", "SUP-013"],
    "Pumps": ["SUP-017", "SUP-010", "SUP-001", "SUP-020", "SUP-008"],
    "Bearings": ["SUP-002", "SUP-014", "SUP-028", "SUP-006"],
    "Couplings": ["SUP-027", "SUP-018", "SUP-016", "SUP-026", "SUP-033"],
    "Spare Parts": ["SUP-019", "SUP-004", "SUP-007", "SUP-012", "SUP-032", "SUP-030", "SUP-024", "SUP-034"],
}
prod_rows = []
pid = 1
for cat, (n, lo, hi, margin, qmean, lead) in cats.items():
    prefix = {"Gearboxes": "GBX", "Electric Motors": "MOT", "Pumps": "PMP",
              "Bearings": "BRG", "Couplings": "CPL", "Spare Parts": "SPR"}[cat]
    for k in range(n):
        cost = float(np.exp(rng.uniform(np.log(lo), np.log(hi))))
        m = float(np.clip(rng.normal(margin, 0.06), 0.08, 0.65))
        sup = rng.choice(cat_suppliers[cat])
        prod_rows.append({
            "product_id": f"{prefix}-{1000 + k}",
            "product_name": f"{cat[:-1] if cat.endswith('s') else cat} {prefix}{1000 + k}",
            "category": cat,
            "unit_cost": round(cost, 2),
            "list_price": round(cost * (1 + m) / (1 - 0.0), 2),
            "supplier_id": sup,
            "lead_time_days": int(np.clip(rng.normal(lead, lead * 0.25), 5, 90)),
            "qty_mean": qmean,
        })
        pid += 1
products = pd.DataFrame(prod_rows)
n_prod = len(products)
# Popularity: heavy-tailed -> ABC structure
products["popularity"] = rng.lognormal(0, 1.35, n_prod)
# Launch / discontinuation
products["launch_date"] = START
new_idx = rng.choice(n_prod, 25, replace=False)
products.loc[new_idx, "launch_date"] = pd.to_datetime(
    rng.choice(pd.date_range("2024-01-01", "2025-06-30", freq="MS"), 25))
remaining = np.setdiff1d(np.arange(n_prod), new_idx)
disc_idx = rng.choice(remaining, 22, replace=False)
products["discontinued_date"] = pd.NaT
products.loc[disc_idx, "discontinued_date"] = pd.to_datetime(
    rng.choice(pd.date_range("2024-03-01", "2025-03-01", freq="MS"), 22))
products["status"] = np.where(products.discontinued_date.notna(), "Discontinued", "Active")

# ----------------------------------------------------------------------------
# Customers
# ----------------------------------------------------------------------------
n_cust = 1250
country = rng.choice(["DE", "AT", "CH", "PL", "CZ", "NL", "FR", "IT"], n_cust,
                     p=[0.58, 0.08, 0.07, 0.08, 0.06, 0.05, 0.04, 0.04])
de_regions = rng.choice(["Germany North", "Germany South", "Germany East", "Germany West"],
                        n_cust, p=[0.22, 0.30, 0.20, 0.28])
region = np.where(country == "DE", de_regions,
          np.where(np.isin(country, ["AT", "CH"]), "Alpine (AT/CH)",
          np.where(np.isin(country, ["PL", "CZ"]), "Central Europe", "Western Europe")))
cities = {
    "Germany North": ["Hamburg", "Bremen", "Hannover", "Kiel", "Rostock"],
    "Germany South": ["München", "Stuttgart", "Nürnberg", "Augsburg", "Ulm"],
    "Germany East": ["Dresden", "Leipzig", "Chemnitz", "Berlin", "Magdeburg"],
    "Germany West": ["Köln", "Düsseldorf", "Dortmund", "Essen", "Frankfurt"],
    "AT": ["Wien", "Linz", "Graz"], "CH": ["Zürich", "Basel", "Bern"],
    "PL": ["Wrocław", "Poznań", "Katowice"], "CZ": ["Praha", "Brno", "Ostrava"],
    "NL": ["Rotterdam", "Eindhoven"], "FR": ["Lyon", "Strasbourg"], "IT": ["Milano", "Torino"],
}
city = [rng.choice(cities[r] if c == "DE" else cities[c]) for c, r in zip(country, region)]
segment = rng.choice(["OEM", "Distributor", "Maintenance & Repair"], n_cust, p=[0.35, 0.25, 0.40])
prefixes = ["Maschinenbau", "Anlagenbau", "Fördertechnik", "Industrieservice", "Automation",
            "Technik", "Werke", "Systems", "Engineering", "Logistik"]
surn = ["Müller", "Schmidt", "Schneider", "Fischer", "Weber", "Meyer", "Wagner", "Becker", "Schulz",
        "Hoffmann", "Koch", "Bauer", "Richter", "Klein", "Wolf", "Schröder", "Neumann", "Schwarz",
        "Zimmermann", "Braun", "Krüger", "Hartmann", "Lange", "Werner", "Krause", "Lehmann"]
legal = {"DE": "GmbH", "AT": "GmbH", "CH": "AG", "PL": "Sp. z o.o.", "CZ": "s.r.o.",
         "NL": "B.V.", "FR": "SAS", "IT": "S.r.l."}
cust_names = [f"{rng.choice(surn)} {rng.choice(prefixes)} {legal[c]}" for c in country]
customers = pd.DataFrame({
    "customer_id": [f"C{100000 + i}" for i in range(n_cust)],
    "customer_name": cust_names, "segment": segment, "country": country,
    "city": city, "sales_region": region,
    "size_weight": rng.lognormal(0, 1.1, n_cust),
})
customers["first_order_date"] = START  # set below

# ----------------------------------------------------------------------------
# Sales order lines
# ----------------------------------------------------------------------------
days = pd.date_range(START, END, freq="D")
days = days[days.dayofweek < 5]
# Remove German public holidays (main ones) and Christmas week
hol = set()
for y in (2023, 2024, 2025):
    hol |= {f"{y}-01-01", f"{y}-05-01", f"{y}-10-03", f"{y}-12-25", f"{y}-12-26", f"{y}-12-31",
            f"{y}-12-24"}
hol |= {"2023-04-07", "2023-04-10", "2023-05-18", "2023-05-29", "2024-03-29", "2024-04-01",
        "2024-05-09", "2024-05-20", "2025-04-18", "2025-04-21", "2025-05-29", "2025-06-09"}
days = days[~days.strftime("%Y-%m-%d").isin(hol)]

season = {1: 1.15, 2: 1.12, 3: 1.18, 4: 1.02, 5: 1.0, 6: 1.03, 7: 0.92, 8: 0.70,
          9: 1.08, 10: 1.07, 11: 1.05, 12: 0.78}
t_years = (days - START).days / 365.25
daily_rate = 64 * np.array([season[m] for m in days.month]) * (1.07 ** t_years)
n_orders_day = rng.poisson(daily_rate)
order_dates = np.repeat(days.values, n_orders_day)
n_orders = len(order_dates)

cw = customers.size_weight.values / customers.size_weight.sum()
ord_cust = rng.choice(n_cust, n_orders, p=cw)
# Region-level demand modifier: Germany West weakens in 2025 (lost a key distributor)
ord_year = pd.DatetimeIndex(order_dates).year.values
cust_region = customers.sales_region.values[ord_cust]
keep = ~((cust_region == "Germany West") & (ord_year == 2025) & (rng.random(n_orders) < 0.17))
order_dates, ord_cust = order_dates[keep], ord_cust[keep]
n_orders = len(order_dates)

orders = pd.DataFrame({
    "order_id": [f"SO-{2300000 + i}" for i in range(n_orders)],
    "order_date": order_dates,
    "cust_idx": ord_cust,
})
orders["n_lines"] = 1 + rng.poisson(1.9, n_orders)
lines = orders.loc[orders.index.repeat(orders.n_lines)].reset_index(drop=True)
lines["line_no"] = lines.groupby("order_id").cumcount() + 1
n_lines = len(lines)

# product choice respecting launch/discontinue dates (vectorised by month)
lines["ym"] = lines.order_date.dt.to_period("M")
prod_idx = np.empty(n_lines, dtype=int)
pop = products.popularity.values
for ym, idx in lines.groupby("ym").indices.items():
    d = ym.to_timestamp()
    avail = (products.launch_date <= d) & (products.discontinued_date.isna() | (products.discontinued_date > d))
    w = pop * avail.values
    # tapering demand for products in the 6 months before discontinuation
    taper = products.discontinued_date.notna() & ((products.discontinued_date - d).dt.days < 180)
    w = np.where(taper.values, w * 0.4, w)
    prod_idx[idx] = rng.choice(n_prod, len(idx), p=w / w.sum())
lines["prod_idx"] = prod_idx
p = products.iloc[prod_idx].reset_index(drop=True)
c = customers.iloc[lines.cust_idx.values].reset_index(drop=True)

qty_mean = p.qty_mean.values * np.where(c.segment.values == "Distributor", 2.2, 1.0)
qty = np.maximum(1, rng.negative_binomial(2, 2 / (2 + qty_mean)))
year = lines.order_date.dt.year.values
price_idx = np.select([year == 2023, year == 2024], [1.0, 1.04], 1.04 * 1.03)
disc = np.select([c.segment.values == "Distributor", c.segment.values == "OEM"],
                 [rng.uniform(0.08, 0.15, n_lines), rng.uniform(0.03, 0.09, n_lines)],
                 rng.uniform(0.0, 0.04, n_lines))
unit_price = np.round(p.list_price.values * price_idx, 2)
cost_idx = np.select([year == 2023, year == 2024], [1.0, 1.06], 1.06 * 1.045)  # costs rise faster
unit_cost = np.round(p.unit_cost.values * cost_idx, 2)

wh_by_region = {"Germany North": "WH-HAM", "Germany West": "WH-HAM", "Western Europe": "WH-HAM",
                "Germany South": "WH-MUC", "Alpine (AT/CH)": "WH-MUC"}
wh = np.array([wh_by_region.get(r, "WH-DRS") for r in c.sales_region.values])
flip = rng.random(n_lines) < 0.12
wh[flip] = "WH-DRS"

req_days = rng.choice([3, 5, 7, 10, 14], n_lines, p=[0.2, 0.3, 0.25, 0.15, 0.1])
requested = lines.order_date + pd.to_timedelta(req_days, "D")
delay = np.where(rng.random(n_lines) < 0.84, -rng.integers(0, 3, n_lines), rng.integers(1, 12, n_lines))
shipped = requested + pd.to_timedelta(delay, "D")

status = rng.choice(["Delivered", "Cancelled", "Returned"], n_lines, p=[0.958, 0.027, 0.015])

sales = pd.DataFrame({
    "OrderID": lines.order_id, "LineNo": lines.line_no,
    "OrderDate": lines.order_date, "CustomerID": c.customer_id, "ProductID": p.product_id,
    "Quantity": qty, "UnitPrice": unit_price, "DiscountPct": np.round(disc, 3),
    "UnitCost": unit_cost, "Warehouse": wh,
    "RequestedDate": requested, "ShipDate": shipped, "Status": status,
})
sales.loc[sales.Status == "Cancelled", "ShipDate"] = pd.NaT
sales.loc[sales.Status == "Returned", "Quantity"] *= -1

# --- first-order date per customer (for dim) ---
fo = sales.groupby("CustomerID").OrderDate.min()
customers["first_order_date"] = customers.customer_id.map(fo)

# ----------------------------------------------------------------------------
# Inventory simulation + purchase orders (monthly (s,Q) policy)
# ----------------------------------------------------------------------------
months = pd.period_range("2023-01", "2025-12", freq="M")
dem = (sales[sales.Status != "Cancelled"]
       .assign(ym=sales.OrderDate.dt.to_period("M"), q=sales.Quantity.clip(lower=0))
       .pivot_table(index="ProductID", columns="ym", values="q", aggfunc="sum", fill_value=0)
       .reindex(index=products.product_id, columns=months, fill_value=0))
wh_share = (sales.assign(q=sales.Quantity.clip(lower=0))
            .pivot_table(index="ProductID", columns="Warehouse", values="q", aggfunc="sum", fill_value=0))
wh_share = wh_share.div(wh_share.sum(axis=1), axis=0).reindex(products.product_id).fillna(1 / 3)

sup_lookup = suppliers.set_index("supplier_id")
po_rows, inv_rows = [], []
po_no = 450000
for i, prod in products.iterrows():
    d = dem.loc[prod.product_id].values.astype(float)
    avg = max(d[:6].mean(), 0.5) if d[:6].sum() > 0 else max(d.mean(), 0.5)
    lt_m = prod.lead_time_days / 30
    stock = avg * (2.0 + rng.uniform(0, 1.5))
    pipeline = []  # (arrival_month_idx, qty, po index)
    disc = prod.discontinued_date
    for mi, ym in enumerate(months):
        mdate = ym.to_timestamp()
        # receipts
        arrived = [x for x in pipeline if x[0] == mi]
        for a in arrived:
            stock += a[1]
        pipeline = [x for x in pipeline if x[0] != mi]
        demand = d[mi]
        stockout = demand > stock
        stock = max(stock - demand, 0)
        # rolling forecast
        lo = max(0, mi - 3)
        f = d[lo:mi + 1].mean() if mi > 0 else avg
        f = max(f, 0.3)
        rop = f * (lt_m + 0.8)
        on_order = sum(x[1] for x in pipeline)
        active = pd.isna(disc) or mdate < disc - pd.DateOffset(months=2)
        launched = mdate >= prod.launch_date - pd.DateOffset(months=1)
        if active and launched and stock + on_order < rop:
            q = int(np.ceil(f * rng.uniform(1.8, 3.2)))
            q = max(q, 1)
            sup = sup_lookup.loc[prod.supplier_id]
            po_date = mdate + pd.Timedelta(days=int(rng.integers(0, 25)))
            promised = po_date + pd.Timedelta(days=prod.lead_time_days)
            otd = sup.base_otd
            defect = sup.base_defect
            late_scale = 6
            if prod.supplier_id == BAD_SUP and po_date >= pd.Timestamp("2025-01-01"):
                otd = 0.58; late_scale = 16; defect = 0.022
            if po_date.year == 2024:
                otd -= 0.015
            on_time = rng.random() < otd
            lateness = -int(rng.integers(0, 4)) if on_time else int(rng.integers(1, late_scale + 8))
            delivered = promised + pd.Timedelta(days=lateness)
            fill = 1.0 if rng.random() < 0.9 else rng.uniform(0.75, 0.98)
            received = int(round(q * fill))
            defective = int(rng.binomial(received, min(defect, 0.5)))
            po_no += 1
            arr_mi = months.get_loc(delivered.to_period("M")) if delivered <= END else None
            po_rows.append({
                "PO_Number": f"PO-{po_no}", "PO_Date": po_date, "SupplierID": prod.supplier_id,
                "ProductID": prod.product_id, "QtyOrdered": q, "UnitCost": prod.unit_cost,
                "PromisedDate": promised,
                "DeliveryDate": delivered if delivered <= END else pd.NaT,
                "QtyReceived": received if delivered <= END else 0,
                "QtyDefective": defective if delivered <= END else 0,
            })
            if arr_mi is not None:
                pipeline.append((max(arr_mi, mi + 1), received - defective))
        for w in ["WH-DRS", "WH-HAM", "WH-MUC"]:
            inv_rows.append((ym.to_timestamp(how="end").normalize(), prod.product_id, w,
                             int(round(stock * wh_share.loc[prod.product_id, w])), bool(stockout)))

purchases = pd.DataFrame(po_rows)
inventory = pd.DataFrame(inv_rows, columns=["SnapshotDate", "ProductID", "Warehouse", "OnHandQty", "StockoutFlag"])

# ----------------------------------------------------------------------------
# Production (MES): shift log + downtime events
# ----------------------------------------------------------------------------
machines = pd.DataFrame({
    "machine_id": [f"CNC-{i:02d}" for i in range(1, 9)] + ["ASM-01", "ASM-02", "ASM-03", "TST-01"],
    "machine_type": ["CNC Machining"] * 8 + ["Assembly Line"] * 3 + ["Test Bench"],
    "hall": ["Hall A"] * 4 + ["Hall B"] * 4 + ["Hall C"] * 4,
    "ideal_cycle_sec": [95, 95, 110, 110, 120, 120, 140, 140, 210, 210, 240, 180],
    "commissioned": [2014, 2015, 2016, 2016, 2018, 2018, 2012, 2019, 2017, 2020, 2021, 2019],
})
BAD_MACHINE = "CNC-07"
reasons = ["Mechanical failure", "Electrical fault", "Changeover", "Material shortage",
           "Planned maintenance", "Quality inspection", "Tooling change", "Operator unavailable"]
reason_p = np.array([0.14, 0.07, 0.27, 0.10, 0.12, 0.10, 0.15, 0.05])
shift_rows, dt_rows = [], []
ev = 0
for _, m in machines.iterrows():
    age = 2025 - m.commissioned
    for day in days:
        n_shifts = 3 if m.machine_type == "CNC Machining" else 2
        if day.month == 8 and rng.random() < 0.35:  # summer shutdown weeks
            continue
        for s in range(1, n_shifts + 1):
            planned = 450
            # downtime events
            lam = 1.1 + 0.02 * age
            rp = reason_p.copy()
            if m.machine_id == BAD_MACHINE and day >= pd.Timestamp("2025-07-01"):
                lam += 1.0; rp[0] *= 3.5
            if day >= pd.Timestamp("2025-02-01") and day <= pd.Timestamp("2025-11-30"):
                rp[3] *= 1.9  # material shortages linked to late castings
            rp = rp / rp.sum()
            k = rng.poisson(lam)
            down_total = 0
            for _ in range(k):
                r = rng.choice(len(reasons), p=rp)
                dur = {0: rng.gamma(2, 28), 1: rng.gamma(2, 18), 2: rng.gamma(4, 6), 3: rng.gamma(2, 22),
                       4: rng.gamma(3, 15), 5: rng.gamma(2, 6), 6: rng.gamma(3, 4), 7: rng.gamma(2, 15)}[r]
                dur = int(min(round(dur), planned - down_total - 30))
                if dur <= 0:
                    continue
                down_total += dur
                ev += 1
                dt_rows.append((f"EV-{ev:06d}", m.machine_id, day, s, reasons[r], dur))
            run = planned - down_total
            perf = np.clip(rng.normal(0.88 - 0.004 * age, 0.04), 0.6, 0.99)
            units = int(run * 60 / m.ideal_cycle_sec * perf)
            scrap_rate = np.clip(rng.normal(0.018 + 0.001 * age, 0.008), 0, 0.12)
            if m.machine_id == BAD_MACHINE and day >= pd.Timestamp("2025-07-01"):
                scrap_rate += 0.02
            scrap = int(rng.binomial(units, scrap_rate))
            shift_rows.append((m.machine_id, day, s, planned, down_total, units, scrap))

production = pd.DataFrame(shift_rows, columns=["MachineID", "ProdDate", "Shift", "PlannedMin",
                                               "DowntimeMin", "UnitsProduced", "UnitsScrap"])
downtime = pd.DataFrame(dt_rows, columns=["EventID", "MachineID", "EventDate", "Shift", "Reason", "DurationMin"])

# ----------------------------------------------------------------------------
# Sales targets (wide format, as finance would send it)
# ----------------------------------------------------------------------------
s_ok = sales[sales.Status != "Cancelled"].merge(customers[["customer_id", "sales_region"]],
                                               left_on="CustomerID", right_on="customer_id")
s_ok["rev"] = s_ok.Quantity * s_ok.UnitPrice * (1 - s_ok.DiscountPct)
rev23 = s_ok[s_ok.OrderDate.dt.year == 2023].groupby(
    ["sales_region", s_ok.OrderDate.dt.month]).rev.sum().unstack()
tgt_rows = []
mon = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
for y, growth in [(2023, 1.0), (2024, 1.10), (2025, 1.19)]:
    for r in rev23.index:
        base = rev23.loc[r].values * growth * rng.uniform(0.97, 1.04)
        tgt_rows.append([r, y] + list(np.round(base, -2)))
targets = pd.DataFrame(tgt_rows, columns=["Sales Region", "Year"] + mon)

# ============================================================================
# Make the raw extracts messy and write them
# ============================================================================
def de_num(x):
    s = f"{x:,.2f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")

raw = sales.copy()
# mixed date formats
mask = rng.random(len(raw)) < 0.35
raw["OrderDate"] = raw.OrderDate.dt.strftime("%Y-%m-%d")
raw.loc[mask, "OrderDate"] = pd.to_datetime(raw.loc[mask, "OrderDate"]).dt.strftime("%d.%m.%Y")
for col in ["RequestedDate", "ShipDate"]:
    raw[col] = raw[col].dt.strftime("%Y-%m-%d")
# German decimals in part of the rows
mask = rng.random(len(raw)) < 0.30
raw["UnitPrice"] = raw.UnitPrice.map(lambda v: f"{v:.2f}")
raw.loc[mask, "UnitPrice"] = sales.loc[mask, "UnitPrice"].map(de_num)
# inconsistent customer IDs
mask = rng.random(len(raw)) < 0.04
raw.loc[mask, "CustomerID"] = raw.loc[mask, "CustomerID"].str.lower() + " "
# missing warehouse
mask = rng.random(len(raw)) < 0.01
raw.loc[mask, "Warehouse"] = ""
# inconsistent status spelling
mask = rng.random(len(raw)) < 0.05
raw.loc[mask, "Status"] = raw.loc[mask, "Status"].str.upper()
# exact duplicate rows (double export)
dups = raw.sample(frac=0.008, random_state=SEED)
raw = pd.concat([raw, dups]).sort_values(["OrderID", "LineNo"]).reset_index(drop=True)
raw.to_csv(RAW / "erp_sales_order_lines.csv", index=False, sep=";", encoding="utf-8")

products.drop(columns=["qty_mean", "popularity"]).rename(columns=str).to_excel(
    RAW / "erp_product_master.xlsx", index=False, sheet_name="Products")
customers.drop(columns=["size_weight"]).to_csv(RAW / "crm_customers.csv", index=False, encoding="utf-8")
suppliers.drop(columns=["base_otd", "base_defect"]).to_csv(RAW / "erp_suppliers.csv", index=False, encoding="utf-8")
purchases.to_csv(RAW / "erp_purchase_orders.csv", index=False, encoding="utf-8")
inventory.to_csv(RAW / "wms_inventory_snapshots.csv", index=False, encoding="utf-8")
production.to_csv(RAW / "mes_shift_log.csv", index=False, encoding="utf-8")
downtime.to_csv(RAW / "mes_downtime_events.csv", index=False, encoding="utf-8")
machines.to_csv(RAW / "mes_machines.csv", index=False, encoding="utf-8")
with pd.ExcelWriter(RAW / "finance_sales_targets.xlsx", engine="openpyxl") as xw:
    targets.to_excel(xw, index=False, sheet_name="Targets", startrow=2)
    xw.sheets["Targets"].cell(row=1, column=1).value = "Sales targets by region (EUR, net revenue) - Controlling"

print("rows:", {"sales_lines": len(raw), "products": n_prod, "customers": n_cust,
                "purchase_orders": len(purchases), "inventory": len(inventory),
                "shifts": len(production), "downtime_events": len(downtime)})
