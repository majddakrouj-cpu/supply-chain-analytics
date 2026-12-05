"""
Compute the headline business insights from the star schema and draw the
README charts.  Outputs docs/insights.md and docs/img/*.png.

Run:  python analysis/insights.py
"""
from pathlib import Path
import sqlite3
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, PercentFormatter

ROOT = Path(__file__).resolve().parents[1]
IMG = ROOT / "docs" / "img"
IMG.mkdir(parents=True, exist_ok=True)
con = sqlite3.connect(ROOT / "data" / "warehouse.db")
q = lambda sql: pd.read_sql_query(sql, con)

# palette (validated reference palette, light mode)
BLUE, ORANGE, GREY, INK, INK2 = "#257de0", "#f47230", "#b9b9b9", "#191919", "#666666"
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": "#d0d0d0",
    "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": "#ececec", "grid.linewidth": 0.8, "axes.axisbelow": True,
    "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlecolor": INK,
    "axes.titlelocation": "left", "figure.dpi": 150, "savefig.bbox": "tight",
})
eur_m = FuncFormatter(lambda v, _: f"€{v/1e6:.0f}M")
I = {}  # insight numbers

# 1) Revenue + margin -------------------------------------------------------
yr = q("""SELECT d.year, SUM(net_revenue) rev, SUM(gross_profit) gp
          FROM fact_sales f JOIN dim_date d ON d.date_key=f.order_date_key GROUP BY d.year""")
yr["gm"] = yr.gp / yr.rev
I["rev_2025"] = yr.rev.iloc[-1]; I["rev_growth_25"] = yr.rev.iloc[-1] / yr.rev.iloc[-2] - 1
I["gm_2023"], I["gm_2025"] = yr.gm.iloc[0], yr.gm.iloc[-1]
I["gp_lost"] = (I["gm_2023"] - I["gm_2025"]) * I["rev_2025"]

qtr = q("""SELECT d.year||'-Q'||d.quarter yq, SUM(net_revenue) rev, SUM(gross_profit) gp
           FROM fact_sales f JOIN dim_date d ON d.date_key=f.order_date_key GROUP BY yq ORDER BY yq""")
fig, ax = plt.subplots(figsize=(8, 3.4))
ax.plot(qtr.yq, qtr.gp / qtr.rev, color=BLUE, lw=2, marker="o", ms=5)
ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
ax.set_ylim(0.16, 0.24)
ax.set_title("Gross margin by quarter: costs rose faster than prices")
for i in (0, len(qtr) - 1):
    ax.annotate(f"{qtr.gp[i]/qtr.rev[i]:.1%}", (i, qtr.gp[i] / qtr.rev[i]), xytext=(0, 8),
                textcoords="offset points", ha="center", color=INK)
plt.xticks(rotation=0, fontsize=8)
fig.savefig(IMG / "gross_margin_trend.png"); plt.close(fig)

# 2) ABC / Pareto -------------------------------------------------------------
p = q("SELECT product_id, SUM(net_revenue) rev FROM fact_sales GROUP BY product_id ORDER BY rev DESC")
p["cum"] = p.rev.cumsum() / p.rev.sum()
p["pct_prod"] = (p.index + 1) / len(p)
a_n = int((p.cum <= 0.80).sum())
I["a_products"], I["a_share_products"] = a_n, a_n / len(p)
I["top20_share"] = p.loc[p.pct_prod <= 0.20, "rev"].sum() / p.rev.sum()
fig, ax = plt.subplots(figsize=(8, 3.6))
ax.plot(p.pct_prod, p.cum, color=BLUE, lw=2)
ax.axhline(0.8, color=GREY, lw=1, ls="--"); ax.axhline(0.95, color=GREY, lw=1, ls="--")
ax.fill_between(p.pct_prod, 0, p.cum, where=p.cum <= 0.8, color=BLUE, alpha=0.10, lw=0)
ax.text(a_n / len(p) / 2 + 0.01, 0.28, f"A: {a_n} SKUs\n{a_n/len(p):.0%} of range\n80% of revenue",
        ha="center", color=INK, fontsize=9)
ax.text(0.99, 0.82, "80%", ha="right", color=INK2, fontsize=8)
ax.text(0.99, 0.965, "95%", ha="right", color=INK2, fontsize=8)
ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
ax.set_xlabel("Share of products (ranked by revenue)"); ax.set_ylabel("Cumulative revenue")
ax.set_title("ABC analysis: a quarter of the range drives 80% of revenue")
fig.savefig(IMG / "abc_pareto.png"); plt.close(fig)

# 3) Target attainment 2025 ----------------------------------------------------
att = q("""WITH a AS (SELECT c.sales_region r, SUM(f.net_revenue) act FROM fact_sales f
             JOIN dim_customer c USING(customer_id) WHERE order_date_key BETWEEN 20250101 AND 20251231 GROUP BY r),
           t AS (SELECT sales_region r, SUM(target_revenue) tgt FROM fact_sales_target
             WHERE month_date_key BETWEEN 20250101 AND 20251231 GROUP BY r)
           SELECT r, act, tgt, act/tgt att FROM a JOIN t USING(r) ORDER BY att""")
w = att.iloc[0]
I["worst_region"], I["worst_att"], I["worst_gap"] = w.r, w.att, w.tgt - w.act
I["total_att"] = att.act.sum() / att.tgt.sum()
gw = q("""SELECT d.year, SUM(f.net_revenue) rev FROM fact_sales f JOIN dim_customer c USING(customer_id)
          JOIN dim_date d ON d.date_key=f.order_date_key WHERE c.sales_region='Germany West' GROUP BY d.year""")
I["gw_yoy"] = gw.rev.iloc[-1] / gw.rev.iloc[-2] - 1
fig, ax = plt.subplots(figsize=(8, 3.6))
colors = [ORANGE if r == w.r else BLUE for r in att.r]
ax.barh(att.r, att.att, color=colors, height=0.6)
ax.axvline(1, color=INK2, lw=1)
for i, v in enumerate(att.att):
    ax.text(v + 0.005, i, f"{v:.0%}", va="center", color=INK, fontsize=9)
ax.set_xlim(0.6, 1.1)
ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
ax.set_title("2025 sales target attainment by region")
ax.grid(axis="y", visible=False)
fig.savefig(IMG / "target_attainment_2025.png"); plt.close(fig)

# 4) Supplier OTIF ---------------------------------------------------------------
otif = q("""SELECT d.year||'-H'||CASE WHEN d.month<=6 THEN 1 ELSE 2 END h,
             CASE WHEN po.supplier_id='SUP-001' THEN 'Kraus Gusswerke' ELSE 'All other suppliers' END grp,
             AVG(on_time_flag*in_full_flag) otif, COUNT(*) n
             FROM fact_purchase_order po JOIN dim_date d ON d.date_key=po.po_date_key
             WHERE is_open=0 GROUP BY h, grp""").pivot(index="h", columns="grp", values="otif")
kr = q("""SELECT substr(po_date_key,1,4) y, AVG(on_time_flag*in_full_flag) otif,
          AVG(CASE WHEN days_late>0 THEN days_late END) late FROM fact_purchase_order
          WHERE supplier_id='SUP-001' AND is_open=0 GROUP BY y""").set_index("y")
I["kraus_otif_24"], I["kraus_otif_25"] = kr.otif["2024"], kr.otif["2025"]
I["kraus_late_25"] = kr.late["2025"]
I["others_otif_25"] = q("""SELECT AVG(on_time_flag*in_full_flag) v FROM fact_purchase_order
                           WHERE supplier_id<>'SUP-001' AND is_open=0 AND po_date_key>=20250101""").v[0]
kraus_cats = q("""SELECT DISTINCT category FROM dim_product WHERE supplier_id='SUP-001'""").category.tolist()
I["kraus_cats"] = " and ".join(sorted(kraus_cats))
fig, ax = plt.subplots(figsize=(8, 3.4))
x = range(len(otif))
ax.plot(x, otif["All other suppliers"], color=BLUE, lw=2, marker="o", ms=5)
ax.plot(x, otif["Kraus Gusswerke"], color=ORANGE, lw=2, marker="o", ms=5)
ax.set_xticks(list(x), otif.index)
ax.text(len(otif) - 0.9, otif["All other suppliers"].iloc[-1], "All other suppliers", va="center", color=INK, fontsize=9)
ax.text(len(otif) - 0.9, otif["Kraus Gusswerke"].iloc[-1], "Kraus Gusswerke", va="center", color=INK, fontsize=9)
ax.set_xlim(-0.3, len(otif) + 0.9)
ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0)); ax.set_ylim(0.3, 1)
ax.set_title("Supplier OTIF (on time in full) by half-year")
fig.savefig(IMG / "supplier_otif.png"); plt.close(fig)

# 5) Material shortage downtime ----------------------------------------------------
ms = q("""SELECT substr(event_date_key,1,4) y, SUM(CASE WHEN reason='Material shortage' THEN duration_min END)/60.0 h
          FROM fact_downtime_event GROUP BY y""").set_index("y").h
I["ms_24"], I["ms_25"] = ms["2024"], ms["2025"]

# 6) OEE CNC-07 -----------------------------------------------------------------------
oee = q("""SELECT machine_id m, substr(prod_date_key,1,4)||'-H'||CASE WHEN CAST(substr(prod_date_key,5,2) AS INT)<=6 THEN 1 ELSE 2 END h,
           SUM(units_good*ideal_cycle_sec/60.0)/SUM(planned_min) oee FROM fact_production_shift GROUP BY m,h""")
pv = oee.pivot(index="h", columns="m", values="oee")
others = pv.drop(columns="CNC-07").median(axis=1)
I["cnc07_h1"], I["cnc07_h2"] = pv["CNC-07"]["2025-H1"], pv["CNC-07"]["2025-H2"]
I["fleet_oee"] = others["2025-H2"]
mf = q("""SELECT COUNT(*) n, SUM(duration_min)/60.0 h FROM fact_downtime_event
          WHERE machine_id='CNC-07' AND reason='Mechanical failure' AND event_date_key>=20250701""")
mf1 = q("""SELECT COUNT(*) n, SUM(duration_min)/60.0 h FROM fact_downtime_event
          WHERE machine_id='CNC-07' AND reason='Mechanical failure' AND event_date_key BETWEEN 20250101 AND 20250630""")
I["cnc07_fail_h2"], I["cnc07_fail_h1"] = int(mf.n[0]), int(mf1.n[0])
I["cnc07_fail_hours_h2"] = mf.h[0]
fig, ax = plt.subplots(figsize=(8, 3.4))
x = range(len(pv))
ax.plot(x, others, color=BLUE, lw=2, marker="o", ms=5)
ax.plot(x, pv["CNC-07"], color=ORANGE, lw=2, marker="o", ms=5)
ax.set_xticks(list(x), pv.index)
ax.text(len(pv) - 0.9, others.iloc[-1], "Median of other 11 machines", va="center", color=INK, fontsize=9)
ax.text(len(pv) - 0.9, pv["CNC-07"].iloc[-1], "CNC-07", va="center", color=INK, fontsize=9)
ax.set_xlim(-0.3, len(pv) + 1.6)
ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0)); ax.set_ylim(0.5, 0.85)
ax.set_title("OEE by half-year: CNC-07 drops in H2 2025")
fig.savefig(IMG / "oee_cnc07.png"); plt.close(fig)

# 7) Dead stock + inventory ---------------------------------------------------------------
inv_total = q("SELECT SUM(stock_value) v FROM fact_inventory_snapshot WHERE snapshot_date_key=20251231").v[0]
dead = q("""WITH ls AS (SELECT product_id, MAX(order_date_key) k FROM fact_sales WHERE status<>'Cancelled' GROUP BY product_id),
            st AS (SELECT product_id, SUM(on_hand_qty) qty, SUM(stock_value) v FROM fact_inventory_snapshot
                   WHERE snapshot_date_key=20251231 GROUP BY product_id)
            SELECT COUNT(*) n, SUM(v) v FROM st LEFT JOIN ls USING(product_id) WHERE qty>0 AND (k IS NULL OR k<20250701)""")
I["inv_total"], I["dead_n"], I["dead_value"] = inv_total, int(dead.n[0]), dead.v[0]
so = q("""SELECT AVG(stockout_flag) v FROM fact_inventory_snapshot i JOIN dim_product p USING(product_id)
          WHERE snapshot_date_key>=20250101 AND warehouse_id='WH-DRS' AND p.status='Active'""").v[0]
I["stockout_rate"] = so

# Monthly revenue chart for README header
m = q("""SELECT d.year_month ym, SUM(net_revenue) rev FROM fact_sales f JOIN dim_date d ON d.date_key=f.order_date_key
         GROUP BY ym ORDER BY ym""")
m["r3"] = m.rev.rolling(3).mean()
fig, ax = plt.subplots(figsize=(8, 3.4))
ax.bar(range(len(m)), m.rev, color="#9dc8f7", width=0.75)
ax.plot(range(len(m)), m.r3, color=BLUE, lw=2)
ax.set_xticks(range(0, len(m), 3), m.ym[::3], fontsize=8)
ax.yaxis.set_major_formatter(eur_m)
ax.text(len(m) - 0.5, m.r3.iloc[-1] * 1.04, "3-month rolling avg", ha="right", color=INK, fontsize=9)
ax.set_title("Monthly net revenue 2023–2025 (Q1 peak, August and December dips)")
ax.grid(axis="x", visible=False)
fig.savefig(IMG / "monthly_revenue.png"); plt.close(fig)

# ------------------------------------------------------------------ write md
f = lambda v: f"€{v/1e6:,.1f}M"
md = f"""# Key Business Insights (FY 2023–2025)

All figures are calculated by `analysis/insights.py` from the star schema.
The company and its data are simulated (see README), the analysis methods are real.

## 1. Margin erosion: growth without profit
Net revenue grew to **{f(I['rev_2025'])}** in 2025 (+{I['rev_growth_25']:.1%} YoY), but gross margin fell from
**{I['gm_2023']:.1%} (2023) to {I['gm_2025']:.1%} (2025)**, because purchase costs rose faster than list prices.
At 2025 volume, that margin gap is worth about **{f(I['gp_lost'])} of gross profit per year**.
*Recommendation:* index price lists to material costs, review distributor discounts.

![](img/gross_margin_trend.png)

## 2. ABC: {I['a_products']} products ({I['a_share_products']:.0%} of the range) generate 80% of revenue
The top 20% of SKUs alone bring {I['top20_share']:.0%} of revenue.
*Recommendation:* highest service level and safety stock for A items, make-to-order / lower stock for C items.

![](img/abc_pareto.png)

## 3. {I['worst_region']} is {f(I['worst_gap'])} behind its 2025 target
{I['worst_region']} reached only **{I['worst_att']:.0%}** of target (revenue {I['gw_yoy']:+.1%} vs 2024), while the
company overall reached {I['total_att']:.0%}.
*Recommendation:* check lost accounts in the region (customer churn analysis), re-plan 2026 targets.

![](img/target_attainment_2025.png)

## 4. One supplier collapsed: Kraus Gusswerke
OTIF fell from **{I['kraus_otif_24']:.0%} (2024) to {I['kraus_otif_25']:.0%} (2025)**; late deliveries averaged
{I['kraus_late_25']:.0f} days late. Other suppliers held {I['others_otif_25']:.0%}. Kraus supplies {I['kraus_cats']}.
In the same year, production downtime caused by **material shortage rose from {I['ms_24']:,.0f} h to
{I['ms_25']:,.0f} h (+{I['ms_25']/I['ms_24']-1:.0%})**.
*Recommendation:* qualify a second source for Kraus parts, raise safety stock for affected SKUs until OTIF recovers.

![](img/supplier_otif.png)

## 5. CNC-07 needs maintenance
OEE of CNC-07 dropped from **{I['cnc07_h1']:.0%} (H1 2025) to {I['cnc07_h2']:.0%} (H2 2025)**, while the other
machines stayed around {I['fleet_oee']:.0%}. Mechanical failures jumped from {I['cnc07_fail_h1']} to
{I['cnc07_fail_h2']} events (≈{I['cnc07_fail_hours_h2']:,.0f} hours of lost time in H2).
*Recommendation:* root-cause analysis and preventive overhaul; consider condition monitoring.

![](img/oee_cnc07.png)

## 6. Dead stock ties up capital
**{I['dead_n']} products** (almost all discontinued) had no sales for 6+ months but still hold
**{f(I['dead_value'])}** of stock, **{I['dead_value']/I['inv_total']:.1%}** of the total inventory value
({f(I['inv_total'])}).
*Recommendation:* sell off / scrap, and add an end-of-life step to the product discontinuation process.

![](img/monthly_revenue.png)
"""
(ROOT / "docs" / "insights.md").write_text(md, encoding="utf-8")
pd.Series(I).to_json(ROOT / "docs" / "insights.json", indent=2)
for k, v in I.items():
    print(f"{k:22} {v}")
