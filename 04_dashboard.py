"""
Streamlit dashboard.

Reads only from warehouse.db, never the raw CSVs — sources feed ELT, ELT
feeds the warehouse, and the warehouse is the single source for reporting.
Every consumer sees the same business rules applied.

Run with: streamlit run 04_dashboard.py
"""


import sqlite3
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Mini Warehouse", layout="wide")
st.title("E-Commerce Mini Data Warehouse")

@st.cache_data
def q(sql):
    with sqlite3.connect("warehouse.db") as con:
        return pd.read_sql(sql, con)

# --- Filter (dimensions are what you filter BY — same idea as GROUP BY) ---
years = q("SELECT DISTINCT year FROM dim_date ORDER BY year").year.tolist()
year = st.sidebar.selectbox("Year", ["All"] + [str(y) for y in years])
where = "" if year == "All" else f"AND d.year = {int(year)}"

# --- KPI row ---
kpi = q(f"""
    SELECT ROUND(SUM(f.price),2) AS revenue,
           COUNT(DISTINCT f.order_id) AS orders,
           ROUND(SUM(f.price)/COUNT(DISTINCT f.order_id),2) AS aov
    FROM fact_order_items f JOIN dim_date d ON d.date_key=f.date_key
    WHERE 1=1 {where}""").iloc[0]
repeat = q(f"""
    WITH per_customer AS (
        SELECT f.customer_key, COUNT(DISTINCT f.order_id) AS n_orders
        FROM fact_order_items f
        JOIN dim_date d ON d.date_key = f.date_key
        WHERE 1=1 {where}
        GROUP BY f.customer_key
    )
   SELECT ROUND(100.0 * SUM(CASE WHEN n_orders > 1 THEN 1 ELSE 0 END)
                 / COUNT(*), 1) AS pct
    FROM per_customer""").iloc[0].pct

c1, c2, c3, c4 = st.columns(4)
c1.metric("Revenue", f"${kpi.revenue:,.0f}")
c2.metric("Orders", f"{int(kpi.orders):,}")
c3.metric("Avg Order Value", f"${kpi.aov:,.2f}")
c4.metric("Repeat Customers", f"{repeat}%")
# --- Monthly revenue trend ---
st.subheader("Monthly Revenue")
trend = q(f"""
    SELECT d.year || '-' || printf('%02d', d.month) AS month,
           SUM(f.price) AS revenue
    FROM fact_order_items f JOIN dim_date d ON d.date_key=f.date_key
    WHERE 1=1 {where} GROUP BY d.year, d.month ORDER BY d.year, d.month""")
st.line_chart(trend.set_index("month"))
st.subheader("Month-over-Month Growth %")
mom = q(f"""
    WITH monthly AS (
        SELECT d.year, d.month, SUM(f.price) AS revenue
        FROM fact_order_items f JOIN dim_date d ON d.date_key = f.date_key
        WHERE 1=1 {where} GROUP BY d.year, d.month
    )
    SELECT year || '-' || printf('%02d', month) AS month,
           ROUND(100.0 * (revenue - LAG(revenue) OVER (ORDER BY year, month))
                 / LAG(revenue) OVER (ORDER BY year, month), 1) AS growth_pct
    FROM monthly""")
st.bar_chart(mom.set_index("month"))
col_a, col_b = st.columns(2)
with col_a:
    st.subheader("Revenue by Category")
    cat = q(f"""
        SELECT p.product_category, SUM(f.price) AS revenue
        FROM fact_order_items f
        JOIN dim_product p ON p.product_key=f.product_key
        JOIN dim_date d ON d.date_key=f.date_key
        WHERE 1=1 {where} GROUP BY 1 ORDER BY 2 DESC""")
    st.bar_chart(cat.set_index("product_category"))
with col_b:
    st.subheader("Revenue by State")
    geo = q(f"""
        SELECT c.customer_state, SUM(f.price) AS revenue
        FROM fact_order_items f
        JOIN dim_customer c ON c.customer_key=f.customer_key
        JOIN dim_date d ON d.date_key=f.date_key
        WHERE 1=1 {where} GROUP BY 1 ORDER BY 2 DESC""")
    st.bar_chart(geo.set_index("customer_state"))

st.caption("All charts query the star schema (fact_order_items + dimensions) — "
           "never the raw CSVs. One source of truth.")
