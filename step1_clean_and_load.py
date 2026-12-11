"""
STEP 1 - Clean the raw data and load it into a SQL database.

What this script fixes:
  1. Duplicate orders              -> removed
  2. Messy city names              -> standardised ("Bangalore", "bengaluru" -> "Bengaluru")
  3. Missing age                   -> filled with the median age
  4. Missing gender / payment      -> filled with "Unknown"
  5. Quantity 0 or negative        -> removed (data-entry errors)
  6. Text dates                    -> real dates

Then it writes the clean tables to  data/ecommerce.db  (SQLite) so we can
answer business questions with SQL in step 2.
Run:  python step1_clean_and_load.py
"""
import sqlite3
from pathlib import Path

import pandas as pd

BASE = Path(__file__).parent
DATA = BASE / "data"
OUT = BASE / "outputs"
OUT.mkdir(exist_ok=True)

customers = pd.read_csv(DATA / "customers.csv")
products = pd.read_csv(DATA / "products.csv")
orders = pd.read_csv(DATA / "orders.csv")
items = pd.read_csv(DATA / "order_items.csv")

report = []  # a small log of every fix, saved to outputs/cleaning_report.txt
def log(msg):
    print(msg)
    report.append(msg)

log("=== RAW DATA ===")
log(f"customers: {len(customers):,} rows | orders: {len(orders):,} rows | order_items: {len(items):,} rows")

# 1) duplicates -----------------------------------------------------------
dup = orders.duplicated().sum()
orders = orders.drop_duplicates().reset_index(drop=True)
log(f"[1] Removed {dup} duplicate order rows")

# 2) city names -----------------------------------------------------------
city_map = {"bengaluru": "Bengaluru", "bangalore": "Bengaluru", "mumbai": "Mumbai", "bombay": "Mumbai",
            "new delhi": "Delhi", "delhi": "Delhi", "chennai": "Chennai", "calcutta": "Kolkata"}
before = customers["city"].nunique()
clean_key = customers["city"].str.strip().str.lower()
customers["city"] = clean_key.map(city_map).fillna(customers["city"].str.strip())
log(f"[2] City names: {before} spellings -> {customers['city'].nunique()} real cities")

# 3/4) missing values ------------------------------------------------------
med_age = customers["age"].median()
log(f"[3] Filled {customers['age'].isna().sum()} missing ages with median age ({med_age:.0f})")
customers["age"] = customers["age"].fillna(med_age).astype(int)
log(f"[4] Filled {customers['gender'].isna().sum()} missing genders and "
    f"{orders['payment_method'].isna().sum()} missing payment methods with 'Unknown'")
customers["gender"] = customers["gender"].fillna("Unknown")
orders["payment_method"] = orders["payment_method"].fillna("Unknown")

# 5) bad quantities --------------------------------------------------------
bad = (items["quantity"] <= 0).sum()
items = items[items["quantity"] > 0]
log(f"[5] Removed {bad} order-item rows with quantity <= 0")

# 6) dates + age groups ----------------------------------------------------
orders["order_date"] = pd.to_datetime(orders["order_date"])
customers["signup_date"] = pd.to_datetime(customers["signup_date"])
customers["age_group"] = pd.cut(customers["age"], [17, 24, 34, 44, 54, 100],
                                labels=["18-24", "25-34", "35-44", "45-54", "55+"]).astype(str)
log("[6] Converted dates to real date type and added an age_group column")

log("=== CLEAN DATA ===")
log(f"customers: {len(customers):,} | orders: {len(orders):,} | order_items: {len(items):,}")

# --------------------------------------------------------------- save to SQLite
db = DATA / "ecommerce.db"
db.unlink(missing_ok=True)
with sqlite3.connect(db) as con:
    customers.assign(signup_date=customers.signup_date.dt.strftime("%Y-%m-%d")).to_sql("customers", con, index=False)
    products.to_sql("products", con, index=False)
    orders.assign(order_date=orders.order_date.dt.strftime("%Y-%m-%d")).to_sql("orders", con, index=False)
    items.to_sql("order_items", con, index=False)
log(f"Saved clean tables to {db.name}")

(OUT / "cleaning_report.txt").write_text("\n".join(report), encoding="utf-8")
