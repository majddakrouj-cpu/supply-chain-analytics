# Supply Chain & Operations Analytics – Elbtal Antriebstechnik GmbH

**End-to-end analytics project: Python ETL → SQL star schema → Power BI (DAX, Power Query, What-if)**

Elbtal Antriebstechnik is a (fictional) mid-sized manufacturer of gearboxes, motors, pumps and
drive components in Dresden, selling to OEMs, distributors and maintenance companies across Europe.
Management wants one place to answer:

- Are we growing **profitably**, and which regions miss their targets?
- Which products matter most, and where is capital stuck in **inventory**?
- Which **suppliers** put production at risk?
- How efficient is the **shop floor** (OEE), and what causes downtime?

![Monthly revenue](docs/img/monthly_revenue.png)

---

## Key findings (FY 2025)

| # | Finding | Impact | Recommendation |
|---|---|---|---|
| 1 | Gross margin fell from **21.6% to 19.0%** (2023 → 2025): purchase costs rose faster than prices | ≈ **€5.4M** gross profit per year | Index price lists to material costs, review distributor discounts |
| 2 | **76 SKUs (24%)** generate 80% of revenue | Stock and service policy should differ by class | ABC-based safety stock |
| 3 | **Germany West** reached only **78%** of its 2025 target (revenue −9.9% YoY) | **€8.8M** below target | Churn analysis of lost accounts |
| 4 | Supplier **Kraus Gusswerke**: OTIF dropped from **85% to 48%**; material-shortage downtime rose **+64%** in the same year | Production stops on gearbox and pump lines | Second source, temporary safety-stock increase |
| 5 | Machine **CNC-07**: OEE fell from **72% to 61%** in H2 2025 (fleet: 75%); mechanical failures 63 → 317 events | ≈ 314 h lost machine time | Root-cause analysis, preventive overhaul |
| 6 | **23 products** without sales for 6+ months still hold **€2.7M** stock (7.8% of inventory) | Tied-up capital | Sell-off / scrap, end-of-life process |

Full analysis with charts: [`docs/insights.md`](docs/insights.md)

<p>
<img src="docs/img/supplier_otif.png" width="49%"> <img src="docs/img/oee_cnc07.png" width="49%">
</p>

---

## Dashboard

7-page Power BI report · [`powerbi/Elbtal_Supply_Chain.pbix`](powerbi/Elbtal_Supply_Chain.pbix) ·
[PDF export (no Power BI needed)](powerbi/Elbtal_Supply_Chain.pdf)

![Executive Overview](docs/img/dashboard_01_executive_overview.png)

| Page | Purpose | Highlights |
|---|---|---|
| Executive Overview | KPIs at a glance | YoY, target attainment, dynamic alert text, conditional colours, page navigator |
| Sales & Profitability | Where revenue and margin come from | Region matrix with target colours, decomposition tree |
| Product ABC | Pareto of the product range | Dynamic cumulative-% measure, A/B/C classes |
| Inventory Health | Capital, turnover, dead stock | Semi-additive measures, What-if service level → safety stock & reorder point |
| Supplier Scorecard | Delivery and quality risk | OTIF trend, delivery-vs-quality scatter, risk score |
| Production & OEE | Shop-floor efficiency | Availability × Performance × Quality, MTBF/MTTR, machine × month heatmap, downtime by reason |
| Scenario Planner | What-if for pricing, demand and cost | Three what-if parameters, actual vs scenario by month and category |

<details>
<summary><b>Show all pages</b></summary>

![Sales & Profitability](docs/img/dashboard_02_sales_profitability.png)
![Product ABC](docs/img/dashboard_03_product_abc.png)
![Inventory Health](docs/img/dashboard_04_inventory_health.png)
![Supplier Scorecard](docs/img/dashboard_05_supplier_scorecard.png)
![Production & OEE](docs/img/dashboard_06_production_oee.png)
![Scenario Planner](docs/img/dashboard_07_scenario_planner.png)

</details>

Row-Level Security: rules for dynamic RLS with `USERPRINCIPALNAME()` are prepared in
[`powerbi/security/`](powerbi/security/) so each regional manager would only see their region.

---

## Architecture

```
 data/raw  (ERP, CRM, WMS, MES, Finance extracts – messy)
     │
     ▼  etl/etl_pipeline.py   (pandas: cleaning, validation, derived measures)
 data/clean/*.csv  +  data/warehouse.db  (SQLite star schema)
     │                          │
     ▼                          ▼
 Power BI (Power Query → model → DAX)     sql/02_analysis_queries.sql (12 business questions)
```

### Star schema

| Facts | Grain | Rows |
|---|---|---:|
| `fact_sales` | order line | 154,643 |
| `fact_purchase_order` | purchase order | 3,823 |
| `fact_inventory_snapshot` | product × warehouse × month-end | 34,560 |
| `fact_production_shift` | machine × day × shift | 23,437 |
| `fact_downtime_event` | downtime event | 29,889 |
| `fact_sales_target` | region × month | 252 |

Dimensions: `dim_date`, `dim_product` (320), `dim_customer` (1,250), `dim_supplier` (35),
`dim_warehouse` (3), `dim_machine` (12).

### Data quality work (from `docs/data_quality_report.md`)

| Issue in raw data | Rows | Fix |
|---|---:|---|
| Duplicate lines from double ERP export | 1,237 | removed |
| Dates in German format `dd.mm.yyyy` mixed with ISO | 54,391 | parsed |
| Prices with German decimal comma `1.234,50` | 46,370 | converted |
| Customer IDs with wrong case / trailing spaces | 6,258 | normalised |
| Inconsistent status spelling | 7,742 | normalised |
| Missing warehouse | 1,628 | imputed from customer's main warehouse |
| Targets in wide Excel format with title rows | 252 cells | unpivoted (pandas **and** Power Query) |

---

## Skills demonstrated

- **Python / pandas**: ETL, data cleaning, validation checks, data quality report, matplotlib
- **SQL**: star-schema design, CTEs, window functions (`LAG`, `RANK`, running totals, moving averages, `SUM() OVER ()`)
- **Power Query (M)**: parameters, custom function, culture-safe typing, unpivot, conditional columns
- **DAX**: time intelligence, semi-additive inventory measures, dynamic ABC/Pareto, OEE, MTBF/MTTR,
  safety stock & reorder point, What-if scenarios, dynamic alert text and colours
- **Data modelling**: star schema, shared dimensions, inactive relationships, date table
- **Security**: dynamic Row-Level Security design (rules + user mapping)
- **Business**: supply chain KPIs (OTIF, turnover, DIO), lean production KPIs (OEE), ABC analysis, margin analysis

---

## Repository structure

```
├── data/
│   ├── raw/                 # messy source extracts (generated)
│   └── clean/               # star-schema tables as CSV (Power BI source)
├── etl/
│   ├── generate_data.py     # simulates ERP/MES data with realistic business patterns
│   └── etl_pipeline.py      # cleaning + loading to SQLite
├── sql/
│   ├── 01_schema.sql        # star schema DDL
│   └── 02_analysis_queries.sql
├── analysis/
│   ├── run_sql.py           # runs all SQL queries -> docs/sql_results.md
│   └── insights.py          # KPIs + charts -> docs/insights.md
├── powerbi/
│   ├── power_query/         # M code for every query
│   ├── dax/measures.dax     # ~100 measures in 10 display folders
│   ├── security/            # RLS rules + user mapping
│   ├── Elbtal_Supply_Chain.pbix  # the Power BI report
│   ├── Elbtal_Supply_Chain.pdf   # PDF export of all 7 pages
│   ├── elbtal_theme.json    # report theme
│   └── BUILD_GUIDE.md       # page-by-page build instructions + expected values
├── docs/                    # insights, SQL results, data quality report, charts
└── run_all.py               # rebuilds everything
```

## How to run

```bash
pip install -r requirements.txt
python run_all.py          # generate data -> ETL -> SQL -> insights (≈ 30 s)
```

Then open `powerbi/Elbtal_Supply_Chain.pbix` and set the **DataFolder** parameter
(Transform data → Edit parameters) to your local `data/clean/` path, then click Refresh.
To rebuild the report from scratch, follow [`powerbi/BUILD_GUIDE.md`](powerbi/BUILD_GUIDE.md).

---

## About the data

The data is **simulated** with `etl/generate_data.py` (fixed random seed, fully reproducible),
because real ERP and MES data from a manufacturer is confidential. The generator models
realistic behaviour – seasonality, Pareto-distributed demand, a (s,Q) reorder policy,
supplier lead times and delays, shift-based production with downtime events – and
deliberately produces messy extracts so that the cleaning steps are realistic.
The analysis methods, SQL, DAX and model are the same as for real company data.

---

**Author:** Majd Dakrouj · M.Sc. Industrial Engineering & Management · Dresden
· [GitHub](https://github.com/majddakrouj-cpu)
