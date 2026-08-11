"""
Generates raw CSVs shaped like the Kaggle Olist e-commerce dataset, so the
pipeline runs end to end without external downloads. To use the real Olist
data, drop its CSVs into raw/ and adjust column names in 02_elt.py.

Output is deliberately normalized for operations rather than analysis —
orders, items, and customers in separate files — which is how source systems
are structured, and the reason a warehouse layer is needed.
"""

import pandas as pd
import numpy as np
import os

np.random.seed(42)  # reproducible — good practice so results are consistent
os.makedirs("raw", exist_ok=True)

N_CUSTOMERS = 800
N_PRODUCTS = 150
N_ORDERS = 3000

# --- customers -------------------------------------------------------------
states = ["UT", "CA", "TX", "NY", "FL", "WA", "CO", "AZ", "ID", "NV"]
cities = {
    "UT": ["Salt Lake City", "Murray", "Provo"], "CA": ["Los Angeles", "San Diego"],
    "TX": ["Austin", "Dallas"], "NY": ["New York", "Buffalo"], "FL": ["Miami", "Tampa"],
    "WA": ["Seattle"], "CO": ["Denver"], "AZ": ["Phoenix"], "ID": ["Boise"], "NV": ["Las Vegas"],
}
cust_states = np.random.choice(states, N_CUSTOMERS, p=[.25,.15,.12,.1,.1,.08,.06,.06,.04,.04])
customers = pd.DataFrame({
    "customer_id": [f"C{i:05d}" for i in range(N_CUSTOMERS)],
    "customer_city": [np.random.choice(cities[s]) for s in cust_states],
    "customer_state": cust_states,
})

# --- products ---------------------------------------------------------------
categories = ["electronics", "home_goods", "sports", "toys", "beauty",
              "books", "garden", "pet_supplies"]
products = pd.DataFrame({
    "product_id": [f"P{i:04d}" for i in range(N_PRODUCTS)],
    "product_category": np.random.choice(categories, N_PRODUCTS),
    "product_weight_g": np.random.randint(50, 8000, N_PRODUCTS),
})

# --- orders (header level) ---------------------------------------------------
# Some customers order repeatedly (power-law-ish) — lets us analyze repeat rate.
order_customers = np.random.choice(
    customers.customer_id,
    N_ORDERS,
    p=(lambda w: w / w.sum())(np.random.pareto(1.5, N_CUSTOMERS) + 0.1),
)
order_dates = pd.to_datetime("2024-01-01") + pd.to_timedelta(
    np.random.randint(0, 730, N_ORDERS), unit="D"
)
statuses = np.random.choice(["delivered", "shipped", "canceled"], N_ORDERS, p=[.9,.07,.03])
orders = pd.DataFrame({
    "order_id": [f"O{i:06d}" for i in range(N_ORDERS)],
    "customer_id": order_customers,
    "order_status": statuses,
    "order_purchase_timestamp": order_dates,
})

# --- order items (line level) -------------------------------------------------
# One order can contain multiple products — this is the granular "fact" data.
rows = []
for oid in orders.order_id:
    for _ in range(np.random.choice([1, 1, 1, 2, 3])):  # most orders = 1 item
        p = products.sample(1).iloc[0]
        rows.append({
            "order_id": oid,
            "product_id": p.product_id,
            "price": round(float(np.random.lognormal(3.4, 0.8)), 2),
            "freight_value": round(float(np.random.uniform(3, 25)), 2),
        })
order_items = pd.DataFrame(rows)

# Inject a little mess on purpose — real data always has some.
order_items.loc[order_items.sample(frac=0.01, random_state=1).index, "price"] = np.nan

customers.to_csv("raw/customers.csv", index=False)
products.to_csv("raw/products.csv", index=False)
orders.to_csv("raw/orders.csv", index=False)
order_items.to_csv("raw/order_items.csv", index=False)
print(f"raw/: {len(customers)} customers, {len(products)} products, "
      f"{len(orders)} orders, {len(order_items)} order items")
