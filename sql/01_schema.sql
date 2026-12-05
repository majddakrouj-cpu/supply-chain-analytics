-- =====================================================================
-- Star schema: Elbtal Antriebstechnik GmbH - Supply Chain & Operations
-- Dialect: SQLite (also runs on PostgreSQL with minor type changes)
-- =====================================================================

DROP TABLE IF EXISTS fact_sales;
DROP TABLE IF EXISTS fact_purchase_order;
DROP TABLE IF EXISTS fact_inventory_snapshot;
DROP TABLE IF EXISTS fact_production_shift;
DROP TABLE IF EXISTS fact_downtime_event;
DROP TABLE IF EXISTS fact_sales_target;
DROP TABLE IF EXISTS dim_date;
DROP TABLE IF EXISTS dim_product;
DROP TABLE IF EXISTS dim_customer;
DROP TABLE IF EXISTS dim_supplier;
DROP TABLE IF EXISTS dim_warehouse;
DROP TABLE IF EXISTS dim_machine;

-- ---------------------------------------------------------------- dims
CREATE TABLE dim_date (
    date_key        INTEGER PRIMARY KEY,      -- yyyymmdd
    date            DATE NOT NULL,
    year            INTEGER, quarter INTEGER, month INTEGER,
    month_name      TEXT, year_month TEXT,
    iso_week        INTEGER, weekday INTEGER, weekday_name TEXT,
    is_working_day  INTEGER
);

CREATE TABLE dim_product (
    product_id        TEXT PRIMARY KEY,
    product_name      TEXT, category TEXT,
    unit_cost         REAL, list_price REAL,
    supplier_id       TEXT REFERENCES dim_supplier(supplier_id),
    lead_time_days    INTEGER,
    launch_date       DATE, discontinued_date DATE, status TEXT
);

CREATE TABLE dim_customer (
    customer_id      TEXT PRIMARY KEY,
    customer_name    TEXT, segment TEXT, country TEXT, city TEXT,
    sales_region     TEXT, first_order_date DATE
);

CREATE TABLE dim_supplier (
    supplier_id   TEXT PRIMARY KEY,
    supplier_name TEXT, country TEXT
);

CREATE TABLE dim_warehouse (
    warehouse_id   TEXT PRIMARY KEY,
    warehouse_name TEXT, city TEXT
);

CREATE TABLE dim_machine (
    machine_id       TEXT PRIMARY KEY,
    machine_type     TEXT, hall TEXT,
    ideal_cycle_sec  INTEGER, commissioned INTEGER
);

-- ---------------------------------------------------------------- facts
CREATE TABLE fact_sales (
    order_id        TEXT, line_no INTEGER,
    order_date_key  INTEGER REFERENCES dim_date(date_key),
    customer_id     TEXT REFERENCES dim_customer(customer_id),
    product_id      TEXT REFERENCES dim_product(product_id),
    warehouse_id    TEXT REFERENCES dim_warehouse(warehouse_id),
    status          TEXT,
    quantity        INTEGER,
    unit_price      REAL, discount_pct REAL, unit_cost REAL,
    gross_revenue   REAL, net_revenue REAL, cogs REAL, gross_profit REAL,
    requested_date  DATE, ship_date DATE,
    days_late       INTEGER, on_time_flag INTEGER,
    PRIMARY KEY (order_id, line_no)
);

CREATE TABLE fact_purchase_order (
    po_number        TEXT PRIMARY KEY,
    po_date_key      INTEGER REFERENCES dim_date(date_key),
    supplier_id      TEXT REFERENCES dim_supplier(supplier_id),
    product_id       TEXT REFERENCES dim_product(product_id),
    qty_ordered      INTEGER, qty_received INTEGER, qty_defective INTEGER,
    unit_cost        REAL, po_value REAL,
    promised_date    DATE, delivery_date DATE,
    days_late        INTEGER, on_time_flag INTEGER, in_full_flag INTEGER,
    is_open          INTEGER
);

CREATE TABLE fact_inventory_snapshot (
    snapshot_date_key INTEGER REFERENCES dim_date(date_key),
    product_id        TEXT REFERENCES dim_product(product_id),
    warehouse_id      TEXT REFERENCES dim_warehouse(warehouse_id),
    on_hand_qty       INTEGER,
    stock_value       REAL,
    stockout_flag     INTEGER,
    PRIMARY KEY (snapshot_date_key, product_id, warehouse_id)
);

CREATE TABLE fact_production_shift (
    machine_id      TEXT REFERENCES dim_machine(machine_id),
    prod_date_key   INTEGER REFERENCES dim_date(date_key),
    shift           INTEGER,
    planned_min     INTEGER, downtime_min INTEGER, run_min INTEGER,
    units_produced  INTEGER, units_scrap INTEGER, units_good INTEGER,
    ideal_cycle_sec INTEGER,
    PRIMARY KEY (machine_id, prod_date_key, shift)
);

CREATE TABLE fact_downtime_event (
    event_id        TEXT PRIMARY KEY,
    machine_id      TEXT REFERENCES dim_machine(machine_id),
    event_date_key  INTEGER REFERENCES dim_date(date_key),
    shift           INTEGER,
    reason          TEXT,
    reason_group    TEXT,      -- Unplanned / Planned / Supply
    duration_min    INTEGER
);

CREATE TABLE fact_sales_target (
    sales_region    TEXT,
    month_date_key  INTEGER REFERENCES dim_date(date_key),
    target_revenue  REAL,
    PRIMARY KEY (sales_region, month_date_key)
);

CREATE INDEX ix_sales_date     ON fact_sales(order_date_key);
CREATE INDEX ix_sales_product  ON fact_sales(product_id);
CREATE INDEX ix_sales_customer ON fact_sales(customer_id);
CREATE INDEX ix_po_supplier    ON fact_purchase_order(supplier_id);
CREATE INDEX ix_inv_product    ON fact_inventory_snapshot(product_id);
CREATE INDEX ix_dt_machine     ON fact_downtime_event(machine_id);
