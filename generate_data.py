"""
STEP 0 - Create the raw dataset for the project.

Real company sales data is private, so this script builds a realistic
Indian e-commerce dataset (2 years: Jan 2024 - Dec 2025) with:
  * festival-season spikes (Oct-Nov: Diwali sales), a January dip and year-on-year growth
  * loyal customers and one-time buyers
  * cancellations and returns
  * some deliberately "dirty" rows (duplicates, messy city names, blank values)
    so the cleaning step has real problems to fix.

A fixed random seed means you get the same data every time you run it.
Run:  python generate_data.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
DATA = Path(__file__).parent / "data"
DATA.mkdir(exist_ok=True)

# ---------------------------------------------------------------- products
catalog = {
    "Electronics":     [("Wireless Earbuds", 1999), ("Smartwatch", 3499), ("Bluetooth Speaker", 2499),
                        ("Power Bank 20000mAh", 1499), ("Laptop Backpack", 1299), ("USB-C Charger", 899),
                        ("Mechanical Keyboard", 3999), ("Wireless Mouse", 799)],
    "Fashion":         [("Cotton T-Shirt", 499), ("Denim Jeans", 1499), ("Kurta Set", 1799), ("Running Shoes", 2999),
                        ("Saree", 2499), ("Hoodie", 1199), ("Sneakers", 2199), ("Sunglasses", 999)],
    "Home & Kitchen":  [("Non-stick Pan", 1199), ("Mixer Grinder", 3299), ("Bedsheet Set", 999), ("Water Bottle", 399),
                        ("Pressure Cooker", 1899), ("LED Desk Lamp", 899), ("Storage Containers", 699)],
    "Beauty":          [("Face Wash", 249), ("Sunscreen SPF50", 449), ("Hair Oil", 299), ("Perfume", 1299),
                        ("Lipstick", 399), ("Beard Trimmer", 1599)],
    "Books":           [("Python Programming Book", 599), ("Novel - Fiction", 349), ("Exam Prep Guide", 449),
                        ("Self-help Book", 399), ("Children's Story Book", 249)],
    "Sports & Fitness": [("Yoga Mat", 799), ("Dumbbell Set", 2499), ("Cricket Bat", 1899), ("Skipping Rope", 249),
                         ("Badminton Racket", 1199), ("Gym Gloves", 449)],
    "Grocery":         [("Basmati Rice 5kg", 649), ("Dry Fruits Pack", 899), ("Green Tea", 299), ("Coffee Powder", 399),
                        ("Olive Oil 1L", 799), ("Snack Combo", 499)],
}
# gross margin differs by category (electronics thin, beauty/fashion fat)
margin = {"Electronics": 0.18, "Fashion": 0.45, "Home & Kitchen": 0.30, "Beauty": 0.50,
          "Books": 0.25, "Sports & Fitness": 0.35, "Grocery": 0.15}
cat_weight = {"Electronics": 0.24, "Fashion": 0.22, "Home & Kitchen": 0.16, "Beauty": 0.12,
              "Books": 0.07, "Sports & Fitness": 0.09, "Grocery": 0.10}

rows = []
pid = 1001
for cat, items in catalog.items():
    for name, price in items:
        rows.append({"product_id": f"P{pid}", "product_name": name, "category": cat,
                     "unit_price": price, "cost_price": round(price * (1 - margin[cat] + rng.normal(0, 0.03)), 0)})
        pid += 1
products = pd.DataFrame(rows)

# ---------------------------------------------------------------- customers
cities = [  # city, state, region, weight
    ("Bengaluru", "Karnataka", "South", 0.16), ("Mysuru", "Karnataka", "South", 0.04),
    ("Chennai", "Tamil Nadu", "South", 0.09), ("Hyderabad", "Telangana", "South", 0.09),
    ("Kochi", "Kerala", "South", 0.04), ("Mumbai", "Maharashtra", "West", 0.13),
    ("Pune", "Maharashtra", "West", 0.07), ("Ahmedabad", "Gujarat", "West", 0.05),
    ("Delhi", "Delhi", "North", 0.13), ("Jaipur", "Rajasthan", "North", 0.04),
    ("Lucknow", "Uttar Pradesh", "North", 0.04), ("Chandigarh", "Punjab", "North", 0.02),
    ("Kolkata", "West Bengal", "East", 0.07), ("Bhubaneswar", "Odisha", "East", 0.02),
    ("Patna", "Bihar", "East", 0.01),
]
cw = np.array([c[3] for c in cities]); cw = cw / cw.sum()

N_CUST = 6000
start, end = pd.Timestamp("2024-01-01"), pd.Timestamp("2025-12-31")
# ~70% of customers already existed before 2024, the rest joined during 2024-2025
old = rng.random(N_CUST) < 0.70
signup = np.where(old,
                  pd.Timestamp("2022-01-01") + pd.to_timedelta(rng.integers(0, 730, N_CUST), unit="D"),
                  start + pd.to_timedelta(rng.integers(0, (end - start).days - 30, N_CUST), unit="D"))
signup = pd.DatetimeIndex(signup)
idx = rng.choice(len(cities), N_CUST, p=cw)
customers = pd.DataFrame({
    "customer_id": [f"C{100000 + i}" for i in range(N_CUST)],
    "signup_date": signup.normalize(),
    "city": [cities[i][0] for i in idx],
    "state": [cities[i][1] for i in idx],
    "region": [cities[i][2] for i in idx],
    "gender": rng.choice(["Male", "Female"], N_CUST, p=[0.54, 0.46]),
    "age": np.clip(rng.normal(31, 8, N_CUST).round(), 18, 65).astype(int),
})

# ---------------------------------------------------------------- orders
# Each customer gets a "loyalty" level: most buy 1-2 times, a few buy a lot.
loyalty = rng.gamma(shape=0.8, scale=2.9, size=N_CUST)

# Monthly seasonality (index 1..12) - Diwali (Oct/Nov) and end-of-year sales are big
season = {1: 0.80, 2: 0.82, 3: 0.92, 4: 0.90, 5: 0.95, 6: 0.93, 7: 0.98,
          8: 1.05, 9: 1.10, 10: 1.55, 11: 1.45, 12: 1.20}
all_days = pd.date_range(start, end, freq="D")
day_w = np.array([season[d.month] * (1.0 + 0.10 * (d.year == 2025)) * (1.12 if d.dayofweek >= 5 else 1.0)
                  for d in all_days])

order_rows, item_rows = [], []
oid = 500000
pay_methods = ["UPI", "Credit Card", "Debit Card", "Cash on Delivery", "Net Banking", "Wallet"]
pay_p = [0.46, 0.16, 0.12, 0.16, 0.05, 0.05]
cat_names = list(cat_weight); cat_p = np.array(list(cat_weight.values())); cat_p /= cat_p.sum()
by_cat = {c: products[products.category == c] for c in cat_names}

def age_cat_p(age):
    """Younger buyers lean to electronics/fashion, older buyers to home, grocery and books."""
    boost = {"Electronics": 1.3, "Fashion": 1.2, "Beauty": 1.1} if age < 30 else \
            {"Home & Kitchen": 1.8, "Grocery": 1.8, "Books": 1.4, "Electronics": 0.7} if age >= 40 else {}
    w = np.array([cat_weight[k] * boost.get(k, 1.0) for k in cat_names])
    return w / w.sum()

for ci, c in customers.iterrows():
    n_orders = 1 + rng.poisson(loyalty[ci])
    valid_days = all_days >= c.signup_date
    w = day_w * valid_days
    w = w / w.sum()
    dates = rng.choice(all_days, size=n_orders, p=w)
    for d in sorted(dates):
        oid += 1
        pay = rng.choice(pay_methods, p=pay_p)
        # Cash-on-Delivery orders get cancelled / refused much more often (a real-world pattern)
        status_p = [0.78, 0.14, 0.08] if pay == "Cash on Delivery" else [0.90, 0.055, 0.045]
        status = rng.choice(["Delivered", "Cancelled", "Returned"], p=status_p)
        month = pd.Timestamp(d).month
        discount = float(rng.choice([0, 5, 10, 15, 20, 30], p=[0.35, 0.15, 0.2, 0.12, 0.1, 0.08]))
        if month in (10, 11):  # festival offers
            discount = float(rng.choice([10, 20, 30, 40], p=[0.3, 0.35, 0.25, 0.1]))
        order_rows.append({"order_id": f"O{oid}", "customer_id": c.customer_id,
                           "order_date": pd.Timestamp(d).strftime("%Y-%m-%d"),
                           "payment_method": pay,
                           "discount_pct": discount, "status": status})
        n_items = rng.choice([1, 2, 3, 4], p=[0.62, 0.25, 0.09, 0.04])
        for _ in range(n_items):
            cat = rng.choice(cat_names, p=age_cat_p(c.age))
            prod = by_cat[cat].sample(1, random_state=int(rng.integers(1e9))).iloc[0]
            qty = int(rng.choice([1, 2, 3], p=[0.8, 0.15, 0.05]))
            item_rows.append({"order_id": f"O{oid}", "product_id": prod.product_id,
                              "quantity": qty, "unit_price": prod.unit_price})

orders = pd.DataFrame(order_rows)
items = pd.DataFrame(item_rows)

# ---------------------------------------------------------------- make it "dirty"
# 1) messy city names in customers
messy = {"Bengaluru": ["bengaluru", "Bangalore", " Bengaluru "], "Mumbai": ["mumbai", "Bombay"],
         "Delhi": ["New Delhi", "delhi"], "Chennai": ["chennai "], "Kolkata": ["Calcutta"]}
for real, variants in messy.items():
    m = customers.index[customers.city == real]
    pick = rng.choice(m, size=int(len(m) * 0.12), replace=False)
    customers.loc[pick, "city"] = rng.choice(variants, size=len(pick))
# 2) missing values
customers.loc[rng.choice(customers.index, 90, replace=False), "age"] = np.nan
customers.loc[rng.choice(customers.index, 60, replace=False), "gender"] = None
orders.loc[rng.choice(orders.index, 350, replace=False), "payment_method"] = None
# 3) duplicate order rows (system double-logged them)
dups = orders.sample(220, random_state=1)
orders = pd.concat([orders, dups]).sample(frac=1, random_state=2).reset_index(drop=True)
# 4) a few bad quantities (0 or negative = data-entry errors)
items.loc[rng.choice(items.index, 40, replace=False), "quantity"] = rng.choice([0, -1], 40)

customers.to_csv(DATA / "customers.csv", index=False)
products.to_csv(DATA / "products.csv", index=False)
orders.to_csv(DATA / "orders.csv", index=False)
items.to_csv(DATA / "order_items.csv", index=False)
print(f"customers={len(customers):,}  products={len(products)}  orders={len(orders):,}  order_items={len(items):,}")
