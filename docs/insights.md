# Key Business Insights (FY 2023–2025)

All figures are calculated by `analysis/insights.py` from the star schema.
The company and its data are simulated (see README), the analysis methods are real.

## 1. Margin erosion: growth without profit
Net revenue grew to **€206.2M** in 2025 (+3.9% YoY), but gross margin fell from
**21.6% (2023) to 19.0% (2025)**, because purchase costs rose faster than list prices.
At 2025 volume, that margin gap is worth about **€5.4M of gross profit per year**.
*Recommendation:* index price lists to material costs, review distributor discounts.

![](img/gross_margin_trend.png)

## 2. ABC: 76 products (24% of the range) generate 80% of revenue
The top 20% of SKUs alone bring 76% of revenue.
*Recommendation:* highest service level and safety stock for A items, make-to-order / lower stock for C items.

![](img/abc_pareto.png)

## 3. Germany West is €8.8M behind its 2025 target
Germany West reached only **78%** of target (revenue -9.9% vs 2024), while the
company overall reached 94%.
*Recommendation:* check lost accounts in the region (customer churn analysis), re-plan 2026 targets.

![](img/target_attainment_2025.png)

## 4. One supplier collapsed: Kraus Gusswerke
OTIF fell from **85% (2024) to 48% (2025)**; late deliveries averaged
11 days late. Other suppliers held 83%. Kraus supplies Gearboxes and Pumps.
In the same year, production downtime caused by **material shortage rose from 733 h to
1,206 h (+64%)**.
*Recommendation:* qualify a second source for Kraus parts, raise safety stock for affected SKUs until OTIF recovers.

![](img/supplier_otif.png)

## 5. CNC-07 needs maintenance
OEE of CNC-07 dropped from **72% (H1 2025) to 61% (H2 2025)**, while the other
machines stayed around 75%. Mechanical failures jumped from 63 to
317 events (≈314 hours of lost time in H2).
*Recommendation:* root-cause analysis and preventive overhaul; consider condition monitoring.

![](img/oee_cnc07.png)

## 6. Dead stock ties up capital
**23 products** (almost all discontinued) had no sales for 6+ months but still hold
**€2.7M** of stock, **7.8%** of the total inventory value
(€34.4M).
*Recommendation:* sell off / scrap, and add an end-of-life step to the product discontinuation process.

![](img/monthly_revenue.png)
