"""
ELT: transforms raw operational data into an analytical star schema.

Grain: one row per product per order (order line item). This is the most
granular monetary event available; coarser aggregations roll up from it.

Facts vs. dimensions: measures (price, freight) live in the fact table;
descriptive context — customer, product, date — lives in dimensions. This
makes "revenue by category by month" a join plus GROUP BY rather than a
multi-table query against operational tables.

Surrogate keys: dimensions use generated integer keys rather than source
IDs, for faster joins and insulation from source-system ID changes.

Date dimension: one row per calendar day with pre-computed attributes
(year, quarter, weekday). Date logic becomes a GROUP BY instead of date
math repeated across queries.

ELT, not ETL: light cleaning in pandas, load to SQLite, analytical work
in SQL.
"""
import pandas as pd
import sqlite3

# ---------- EXTRACT ----------
customers = pd.read_csv("raw/customers.csv")
products = pd.read_csv("raw/products.csv")
orders = pd.read_csv("raw/orders.csv", parse_dates=["order_purchase_timestamp"])
items = pd.read_csv("raw/order_items.csv")

# Cleaning decisions.
# 1. Drop line items with missing price (~1%): revenue that can't be
#    measured can't be analyzed. Imputing was an option, unnecessary here.
items = items.dropna(subset=["price"])
# 2. Keep only delivered/shipped orders — canceled orders aren't revenue.
#    This business rule is applied once, during load, so every downstream
#    consumer gets the same numbers.
orders = orders[orders.order_status.isin(["delivered", "shipped"])]
items = items[items.order_id.isin(orders.order_id)]

# --- dim_customer ---
dim_customer = customers.copy()
dim_customer["customer_key"] = range(1, len(dim_customer) + 1)  # surrogate key
dim_customer = dim_customer[["customer_key", "customer_id",
                             "customer_city", "customer_state"]]

# --- dim_product ---
dim_product = products.copy()
dim_product["product_key"] = range(1, len(dim_product) + 1)
dim_product = dim_product[["product_key", "product_id",
                           "product_category", "product_weight_g"]]

# --- dim_date: one row per calendar day in our data range ---
dates = pd.date_range(orders.order_purchase_timestamp.min().normalize(),
                      orders.order_purchase_timestamp.max().normalize())
dim_date = pd.DataFrame({
    "date_key": dates.strftime("%Y%m%d").astype(int),  # smart key: 20240115
    "full_date": dates.strftime("%Y-%m-%d"),
    "year": dates.year, "quarter": dates.quarter, "month": dates.month,
    "month_name": dates.strftime("%b"),
    "day_of_week": dates.strftime("%a"),
    "is_weekend": dates.dayofweek.isin([5, 6]).astype(int),
})

# --- fact_order_items: grain = one product on one order ---
fact = (items
        .merge(orders[["order_id", "customer_id", "order_purchase_timestamp"]],
               on="order_id")
        .merge(dim_customer[["customer_key", "customer_id"]], on="customer_id")
        .merge(dim_product[["product_key", "product_id"]], on="product_id"))
fact["date_key"] = fact.order_purchase_timestamp.dt.strftime("%Y%m%d").astype(int)
fact = fact[["order_id", "date_key", "customer_key", "product_key",
             "price", "freight_value"]]
# Fact table holds foreign keys and numeric measures only; descriptive
# attributes live in the dimensions.

# ---------- LOAD ----------
con = sqlite3.connect("warehouse.db")
for name, df in [("dim_customer", dim_customer), ("dim_product", dim_product),
                 ("dim_date", dim_date), ("fact_order_items", fact)]:
    df.to_sql(name, con, if_exists="replace", index=False)
    print(f"loaded {name}: {len(df)} rows")

# Indexes on fact FKs — the join columns analysts hit constantly.
for col in ["date_key", "customer_key", "product_key"]:
    con.execute(f"CREATE INDEX IF NOT EXISTS ix_fact_{col} ON fact_order_items({col})")
con.commit()
con.close()
print("warehouse.db built.")
