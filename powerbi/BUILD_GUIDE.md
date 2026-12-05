# Power BI Build Guide

Step-by-step instructions to build `Elbtal_Supply_Chain.pbix` from the files in this repo.
Expected time: 2–3 working days. Build it yourself and you will be able to explain every
measure in an interview.

---

## 0. Before you start

1. Install Python 3.11+ and run `pip install -r requirements.txt`, then `python run_all.py`
   (or use the CSVs already in `data/clean/`).
2. Power BI Desktop (free, Windows). *File > Options > Preview features*: nothing special needed.
3. *File > Options > Current file > Regional settings*: leave as is. The Power Query
   function forces `en-US` parsing, so German Windows settings are fine.

---

## 1. Power Query (Get data)

1. **Home > Transform data** to open Power Query.
2. Create the two parameters `DataFolder` and `RawFolder` and the function `fnLoadCsv`
   from `power_query/00_parameters_and_function.m` (*New Source > Blank Query > Advanced Editor*, paste,
   rename the query).
3. Create one blank query per block in `01_dimensions.m`, `02_facts.m`, `03_targets_unpivot.m`,
   `04_region_and_security.m`. The query name is in each block's header comment.
4. Right-click `fnLoadCsv`, `DataFolder`, `RawFolder` > uncheck **Enable load**.
5. Organise queries into groups: *Parameters*, *Dimensions*, *Facts*, *Security*.
6. **Close & Apply.**

> `Targets` reads the raw Controlling Excel file (wide format, title row) and unpivots it.
> Mention this in interviews: it is the Power Query part of the project.

---

## 2. Data model (Model view)

### Relationships (all single direction, many-to-one, from fact to dimension)

| From (many) | To (one) |
|---|---|
| `Sales[order_date_key]` | `'Date'[date_key]` |
| `Sales[customer_id]` | `Customer[customer_id]` |
| `Sales[product_id]` | `Product[product_id]` |
| `Sales[warehouse_id]` | `Warehouse[warehouse_id]` |
| `Customer[sales_region]` | `Region[sales_region]` |
| `Targets[sales_region]` | `Region[sales_region]` |
| `Targets[month_date_key]` | `'Date'[date_key]` |
| `'Purchase Orders'[po_date_key]` | `'Date'[date_key]` |
| `'Purchase Orders'[supplier_id]` | `Supplier[supplier_id]` |
| `'Purchase Orders'[product_id]` | `Product[product_id]` |
| `Product[supplier_id]` | `Supplier[supplier_id]` – **set to inactive** (avoids ambiguous paths; use `USERELATIONSHIP` if needed) |
| `Inventory[snapshot_date_key]` | `'Date'[date_key]` |
| `Inventory[product_id]` | `Product[product_id]` |
| `Inventory[warehouse_id]` | `Warehouse[warehouse_id]` |
| `Production[prod_date_key]` | `'Date'[date_key]` |
| `Production[machine_id]` | `Machine[machine_id]` |
| `Downtime[event_date_key]` | `'Date'[date_key]` |
| `Downtime[machine_id]` | `Machine[machine_id]` |

`RegionAccess` has **no** relationship (it is only read by the RLS rule).

### Model settings

- `'Date'` > *Mark as date table* > column `date`.
- Sort `'Date'[month_name]` by `'Date'[month]`.
- Hide all key columns in fact tables (`*_key`, `*_id`) and the `RegionAccess` table.
- Set formats: currency columns `€ #,0`, percentages `0.0%`.
- Create a hierarchy in `'Date'`: year > quarter > month_name > date.
- Create a hierarchy in `Product`: category > product_id.
- Create a hierarchy in `Customer`: sales_region > country > city > customer_name.

Take a screenshot of the model view for the README (`docs/img/data_model.png`).

---

## 3. Measures

1. *Home > Enter data* > table `_Measures` with one column > load > hide the column.
2. Create the what-if parameters (*Modeling > New parameter > Numeric range*):

| Name | Min | Max | Increment | Default |
|---|---|---|---|---|
| Service Level | 0.80 | 0.99 | 0.01 | 0.95 |
| Demand Growth | -0.20 | 0.30 | 0.01 | 0 |
| Price Change | -0.05 | 0.10 | 0.005 | 0 |
| Cost Inflation | -0.05 | 0.15 | 0.005 | 0 |

3. Create the field parameter `Metric` (*Modeling > New parameter > Fields*): Revenue, Gross Profit, Units Sold, Orders.
4. Add the three calculated columns on `Product` (`Total Revenue`, `Cumulative Share`, `ABC Class`).
5. Create every measure from `dax/measures.dax` and put each into its display folder.

### Check your model against these values

If your numbers match these, the model is correct (filter: year = 2025).

| Measure | Expected (2025) |
|---|---:|
| Revenue | € 206,194,064 |
| Revenue YoY % | 3.9% |
| Gross Margin % | 19.0% |
| Orders | 18,509 |
| Target Attainment % | 93.9% |
| Customer OTD % | 84.2% |
| OTIF % | 80.8% |
| Defect Rate % | 1.21% |
| OEE % | 74.2% |
| Stock Value (Dec 2025) | € 34,441,094 |
| Inventory Turnover | 6.26 |
| Material Shortage Hours | 1,206 |

---

## 4. Report pages

Import the theme first: *View > Themes > Browse for themes* > `elbtal_theme.json`.
Canvas 1280 × 720. Each page: title text box top left, slicers in **one row** under the title
(Year, Region, Category), navigation buttons on the left side.

### Page 1 – Executive Overview
*Question: how is the business doing, and what needs attention?*
- 8 KPI cards: Revenue (with YoY % as reference label), Gross Margin % (with Δ pp), Target Attainment %,
  Customer OTD %, OTIF %, OEE %, Stock Value, Dead Stock Value. Use the `Color …` measures for conditional formatting.
- Line + clustered column: Revenue (columns) and Target (line) by month.
- Line: Gross Margin % by quarter.
- Filled map: Revenue by `Customer[country_name]`.
- Text card with `[Alert Text]` across the bottom.

### Page 2 – Sales & Profitability
- Matrix: Region × Year with Revenue, YoY %, GM %, Target Attainment % (icons via conditional formatting).
- **Decomposition tree**: Revenue by Region > Segment > Category > Customer.
- Waterfall: Revenue YoY by region (category = Region, breakdown = year).
- Line chart with the **field parameter** `Metric` on the Y-axis and month on X: one chart, four metrics.
- Line: Revenue YTD vs Revenue PYTD.
- Scatter: products, X = Revenue, Y = Gross Margin %, size = Units Sold, legend = ABC Class.

### Page 3 – Product ABC (Pareto)
- Line and clustered column chart: X = `Product[product_id]` sorted by Revenue desc,
  columns = Revenue, line = `Cumulative Revenue %`, constant line at 80% and 95%.
- Cards: number of A / B / C products and their revenue share.
- Table: product, category, ABC Class, Revenue, GM %, Stock Value, Days of Inventory.
- Slicer: Category. Insight to show: *"76 SKUs (24%) = 80% of revenue."*

### Page 4 – Inventory Health
- Line: Stock Value by month (semi-additive measure, so it does not sum over months).
- Bar: Inventory Turnover and Days of Inventory by category.
- Table: Dead stock (product, status, last sale, Dead Stock Value), sorted desc.
- **What-if**: Service Level slicer, then table with product, Stock Qty, Safety Stock (units), Reorder Point (units), Reorder Flag.
  Card: Products Below Reorder Point, Safety Stock Value. Show how a higher service level raises the capital tied up.
- Card: Stockout Rate %.

### Page 5 – Supplier Scorecard
- Matrix: Supplier with POs Closed, Spend, OTD %, In Full %, OTIF %, Avg Days Late, Defect Rate %, Risk Score.
  Background colour on OTIF % via `[Color OTIF]`; data bars on Spend.
- Line: OTIF % by `'Date'[year_half]` (drill on supplier via slicer; highlight Kraus Gusswerke).
- Scatter: X = OTIF %, Y = Defect Rate %, size = Spend: suppliers bottom-right are the problem.
- Column: POs by `delay_bucket`.
- Dynamic title: `[Title Supplier]`.

### Page 6 – Production & OEE
- Cards: OEE %, Availability %, Performance %, Quality %, MTBF (h), MTTR (h).
- Bar: OEE % by machine with constant line `[OEE Target]`, colour via `[Color OEE]`.
- Matrix heatmap: Machine × month with OEE % (background colour scale).
- Pareto: Downtime Hours by reason (column + cumulative % line).
- Line: Material Shortage Hours by month: put it next to the Kraus OTIF line from page 5 and explain the link.

### Page 7 – Scenario Planner
- Sliders for Demand Growth, Price Change, Cost Inflation.
- Cards: Scenario Revenue, Scenario Gross Profit, Scenario Gross Margin %, Scenario GP vs Actual,
  Price Increase to Reach Margin.
- Clustered column: Gross Profit vs Scenario Gross Profit by category.
- Story to tell: *"With 4.5% cost inflation, a price increase of X% restores the 2023 margin."*

### Drill-through & tooltip pages
- **Product Detail** (drill-through on `Product[product_id]`): monthly sales, stock trend, supplier, ABC class, reorder status.
- **Supplier Detail** (drill-through on `Supplier[supplier_name]`): OTIF trend, PO list, defect trend.
- **Tooltip page** (size: tooltip): small OTIF trend line; assign it to the supplier matrix.

### Forecast
On the monthly revenue line chart (continuous date axis): *Analytics pane > Forecast*,
6 months, 95% confidence, seasonality 12.

### Navigation & polish
- Buttons with *Page navigation* on every page; bookmarks to reset slicers.
- Sync slicers (Year, Region) across pages.
- Alt text on every visual. Check *View > Performance analyzer* (all visuals < 1 s).

---

## 5. Row-Level Security

See [`security/RLS.md`](security/RLS.md).

## 6. Publish

- If you have a Power BI work/school account where *Publish to web* is allowed, publish and put the
  link in the README. Otherwise record a 60–90 second video walkthrough (works just as well for recruiters).
- Export each page as PNG to `docs/img/` and link them in the README.
- Save the `.pbix` in `powerbi/`. GitHub rejects single files over 100 MB; check the size before pushing.
