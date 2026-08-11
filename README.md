# Mini E-Commerce Data Warehouse

A small end-to-end data warehousing project: raw operational data → Python ELT → dimensional (star schema) model in SQLite → analytical SQL → Streamlit dashboard.

## Why this architecture

Source systems store data the way the *business operates* (an orders table, an items table, a customers table — normalized, transactional). Analysts need data organized the way the *business asks questions*: revenue **by** month, **by** category, **by** region. A data warehouse restructures operational data into an analytical model so those questions become simple, fast, consistent queries — and so business rules (like "canceled orders don't count as revenue") are applied once, in one place, instead of differently by every analyst.

## The model

Star schema, with one fact table and three dimensions:

```
                 dim_date
                    |
 dim_customer -- fact_order_items -- dim_product
```

**Grain:** one row in `fact_order_items` = one product on one order. I chose the most granular level available because you can always aggregate up (line items → orders → monthly totals) but can never drill below your grain.

**Fact table** holds foreign keys plus numeric measures (`price`, `freight_value`). **Dimensions** hold descriptive attributes — who bought (`dim_customer`: city, state), what (`dim_product`: category, weight), when (`dim_date`: year, quarter, month, weekday, weekend flag).

**Design decisions and reasoning:**

- **Surrogate keys** — each dimension gets its own integer key rather than reusing source-system IDs, keeping the warehouse insulated from source ID changes and making joins fast.
- **A date dimension** — one row per calendar day with pre-computed attributes, so questions like "weekend vs. weekday sales" or "revenue by quarter" are plain GROUP BYs rather than date math repeated in every query.
- **Business rules in the ELT** — canceled orders and unpriceable line items are excluded during transform, so every downstream consumer sees the same numbers.
- **The dashboard reads only the warehouse, never raw files** — sources → ELT → warehouse → BI. One source of truth.

## Running it

```bash
pip install pandas streamlit
python 01_generate_data.py     # creates raw/ CSVs (synthetic Olist-style data)
python 02_elt.py               # builds warehouse.db (star schema + indexes)
streamlit run 04_dashboard.py  # interactive dashboard
```

`03_queries.sql` contains six analytical queries (trend, top-N, geography, repeat-customer rate, month-over-month growth via window functions, weekend/weekday split).

