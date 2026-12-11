"""
STEP 3 - Deeper analysis in Python (pandas + matplotlib).

  A. Monthly revenue trend chart
  B. Category revenue and profit margin charts
  C. Cancellation rate by payment method chart
  D. RFM customer segmentation  (who are our best / at-risk customers?)
  E. Cohort retention table     (do customers come back after their first order?)

All charts go to outputs/charts/, tables to outputs/.
Run:  python step3_python_analysis.py
"""
import sqlite3
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd

BASE = Path(__file__).parent
sys.stdout.reconfigure(encoding="utf-8")  # lets Windows print the ₹ symbol
OUT = BASE / "outputs"
CH = OUT / "charts"
CH.mkdir(parents=True, exist_ok=True)

# ---- chart style (one calm look for every chart) ----
BLUE, ORANGE, GRAY, TEXT, MUTED = "#257de0", "#f47230", "#bdbdbd", "#191919", "#666666"
plt.rcParams.update({
    "figure.dpi": 130, "font.size": 10, "axes.edgecolor": GRAY, "axes.labelcolor": MUTED,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": "#ececec", "grid.linewidth": 0.8, "axes.axisbelow": True,
    "axes.titleweight": "bold", "axes.titlesize": 12, "axes.titlecolor": TEXT,
})
rupees_lakh = mtick.FuncFormatter(lambda v, _: f"₹{v/1e5:,.0f}L")

# ---- load one flat table: one row per item sold ----
with sqlite3.connect(BASE / "data" / "ecommerce.db") as con:
    df = pd.read_sql_query("""
        SELECT o.order_id, o.customer_id, o.order_date, o.status, o.payment_method, o.discount_pct,
               oi.quantity, oi.unit_price, p.product_name, p.category, p.cost_price,
               c.city, c.region, c.age_group, c.gender
        FROM orders o
        JOIN order_items oi ON oi.order_id = o.order_id
        JOIN products p ON p.product_id = oi.product_id
        JOIN customers c ON c.customer_id = o.customer_id
    """, con, parse_dates=["order_date"])
    orders_all = pd.read_sql_query("SELECT * FROM orders", con, parse_dates=["order_date"])

df["net_revenue"] = df.quantity * df.unit_price * (1 - df.discount_pct / 100)
df["profit"] = df.net_revenue - df.quantity * df.cost_price
sales = df[df.status == "Delivered"].copy()
sales.to_csv(OUT / "clean_sales_flat.csv", index=False)  # handy for Power BI / Excel / Tableau

# ===================================================== A. monthly trend
monthly = sales.set_index("order_date").resample("MS")["net_revenue"].sum()
fig, ax = plt.subplots(figsize=(10, 4))
ax.plot(monthly.index, monthly.values, color=BLUE, lw=2, marker="o", ms=4)
peak = monthly.idxmax()
ax.annotate(f"Peak: {peak:%b %Y}\n₹{monthly.max()/1e5:,.1f} lakh", (peak, monthly.max()),
            xytext=(-110, -10), textcoords="offset points", color=TEXT, fontsize=9,
            arrowprops=dict(arrowstyle="-", color=MUTED))
for yr in (2024, 2025):
    ax.axvspan(pd.Timestamp(f"{yr}-10-01"), pd.Timestamp(f"{yr}-11-30"), color="#f2a600", alpha=0.12, lw=0)
ax.text(pd.Timestamp("2024-10-05"), monthly.min(), "Festival\nseason", fontsize=8, color=MUTED)
ax.yaxis.set_major_formatter(rupees_lakh)
ax.set_title("Monthly net revenue, Jan 2024 – Dec 2025")
fig.tight_layout(); fig.savefig(CH / "01_monthly_revenue.png"); plt.close(fig)

# ===================================================== B. categories
cat = sales.groupby("category").agg(revenue=("net_revenue", "sum"), profit=("profit", "sum"))
cat["margin_pct"] = 100 * cat.profit / cat.revenue
cat = cat.sort_values("revenue")
fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
a1.barh(cat.index, cat.revenue, color=BLUE, height=0.6)
a1.xaxis.set_major_formatter(rupees_lakh); a1.set_title("Revenue by category")
a2.barh(cat.index, cat.margin_pct, color=BLUE, height=0.6)
for y, v in enumerate(cat.margin_pct):
    a2.text(v + 0.6, y, f"{v:.1f}%", va="center", fontsize=9, color=TEXT)
a2.set_title("Profit margin after discounts"); a2.xaxis.set_major_formatter(mtick.PercentFormatter())
a1.grid(axis="y", visible=False); a2.grid(axis="y", visible=False)
fig.tight_layout(); fig.savefig(CH / "02_category_revenue_margin.png"); plt.close(fig)

# ===================================================== C. payment methods
pm = orders_all.groupby("payment_method")["status"].apply(lambda s: 100 * (s != "Delivered").mean()).sort_values()
fig, ax = plt.subplots(figsize=(8, 3.6))
colors = [ORANGE if m == "Cash on Delivery" else GRAY for m in pm.index]
ax.barh(pm.index, pm.values, color=colors, height=0.6)
for y, v in enumerate(pm.values):
    ax.text(v + 0.3, y, f"{v:.1f}%", va="center", fontsize=9, color=TEXT)
ax.xaxis.set_major_formatter(mtick.PercentFormatter()); ax.grid(axis="y", visible=False)
ax.set_title("Share of orders cancelled or returned, by payment method")
fig.tight_layout(); fig.savefig(CH / "03_payment_failure_rate.png"); plt.close(fig)

# ===================================================== D. RFM segmentation
# R = Recency  : days since last order (smaller is better)
# F = Frequency: number of orders
# M = Monetary : total money spent
snapshot = sales.order_date.max() + pd.Timedelta(days=1)
rfm = sales.groupby("customer_id").agg(
    recency=("order_date", lambda d: (snapshot - d.max()).days),
    frequency=("order_id", "nunique"),
    monetary=("net_revenue", "sum"))
# score each from 1 (worst) to 5 (best) using quintiles
rfm["R"] = pd.qcut(rfm.recency, 5, labels=[5, 4, 3, 2, 1]).astype(int)
rfm["F"] = pd.qcut(rfm.frequency.rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(int)
rfm["M"] = pd.qcut(rfm.monetary, 5, labels=[1, 2, 3, 4, 5]).astype(int)

def segment(r):
    if r.R >= 4 and r.F >= 4:
        return "Champions"
    if r.F >= 4:
        return "Loyal (slipping)" if r.R <= 2 else "Loyal"
    if r.R >= 4 and r.F <= 2:
        return "New / Promising"
    if r.R <= 2 and r.M >= 3:
        return "At Risk (big spenders gone quiet)"
    if r.R <= 2:
        return "Lost / Hibernating"
    return "Needs Attention"

rfm["segment"] = rfm.apply(segment, axis=1)
rfm.to_csv(OUT / "rfm_customer_segments.csv")
seg = rfm.groupby("segment").agg(customers=("monetary", "size"), revenue=("monetary", "sum"),
                                 avg_spend=("monetary", "mean"), avg_days_since_last=("recency", "mean"))
seg["pct_customers"] = 100 * seg.customers / seg.customers.sum()
seg["pct_revenue"] = 100 * seg.revenue / seg.revenue.sum()
seg = seg.sort_values("revenue", ascending=False).round(1)
seg.to_csv(OUT / "rfm_segment_summary.csv")

s2 = seg.sort_values("pct_revenue")
fig, ax = plt.subplots(figsize=(9, 4))
ax.barh(s2.index, s2.pct_revenue, color=BLUE, height=0.6)
for y, (pr, pc) in enumerate(zip(s2.pct_revenue, s2.pct_customers)):
    ax.text(pr + 0.5, y, f"{pr:.0f}% of revenue  ·  {pc:.0f}% of customers", va="center", fontsize=8.5, color=TEXT)
ax.set_xlim(0, s2.pct_revenue.max() * 1.6)
ax.xaxis.set_major_formatter(mtick.PercentFormatter()); ax.grid(axis="y", visible=False)
ax.set_title("RFM customer segments: share of revenue")
fig.tight_layout(); fig.savefig(CH / "04_rfm_segments.png"); plt.close(fig)

# ===================================================== E. cohort retention
# cohort = the month of a customer's FIRST order. For each later month we
# check what % of that cohort ordered again.
s = sales[["customer_id", "order_date"]].drop_duplicates()
s["order_month"] = s.order_date.dt.to_period("M")
s["cohort"] = s.groupby("customer_id").order_month.transform("min")
s["months_after"] = (s.order_month - s.cohort).apply(lambda x: x.n)
s = s[s.cohort >= pd.Period("2024-01", "M")]
counts = s.groupby(["cohort", "months_after"]).customer_id.nunique().unstack(fill_value=0)
retention = (counts.div(counts[0], axis=0) * 100).iloc[:12, :7]   # first 12 cohorts, months 0-6
retention.index = retention.index.astype(str)
retention.round(1).to_csv(OUT / "cohort_retention.csv")

fig, ax = plt.subplots(figsize=(8, 5.4))
show = retention.iloc[:, 1:]  # month 0 is always 100%
im = ax.imshow(show.values, cmap="Blues", vmin=0, vmax=max(30, np.nanmax(show.values)), aspect="auto")
ax.set_xticks(range(show.shape[1]), [f"M+{c}" for c in show.columns])
ax.set_yticks(range(show.shape[0]), show.index)
for i in range(show.shape[0]):
    for j in range(show.shape[1]):
        v = show.values[i, j]
        ax.text(j, i, f"{v:.0f}%", ha="center", va="center", fontsize=8,
                color="white" if v > 0.6 * im.get_clim()[1] else TEXT)
ax.grid(False)
ax.set_xlabel("Months after first purchase"); ax.set_ylabel("First-purchase month (cohort)")
ax.set_title("Cohort retention: % of customers who bought again")
fig.tight_layout(); fig.savefig(CH / "05_cohort_retention.png"); plt.close(fig)

# ===================================================== print key findings
yr = sales.groupby(sales.order_date.dt.year).net_revenue.sum()
festival = sales[sales.order_date.dt.month.isin([10, 11])].groupby("order_date").net_revenue.sum().mean()
normal = sales[~sales.order_date.dt.month.isin([10, 11])].groupby("order_date").net_revenue.sum().mean()
cod = pm.get("Cash on Delivery"); others = pm.drop(["Cash on Delivery", "Unknown"], errors="ignore").mean()
findings = [
    f"Total net revenue: ₹{sales.net_revenue.sum()/1e7:.2f} crore, profit margin {100*sales.profit.sum()/sales.net_revenue.sum():.1f}%",
    f"Revenue grew {100*(yr[2025]/yr[2024]-1):.0f}% from 2024 to 2025",
    f"Festival days (Oct-Nov) earn {100*(festival/normal-1):.0f}% more revenue per day than normal days",
    f"Electronics is #1 in revenue but has only {cat.loc['Electronics','margin_pct']:.1f}% margin; "
    f"Fashion earns {cat.loc['Fashion','margin_pct']:.1f}%",
    f"Cash on Delivery orders fail {cod:.1f}% of the time vs {others:.1f}% for other methods",
    f"Champions are {seg.loc['Champions','pct_customers']:.0f}% of customers but bring "
    f"{seg.loc['Champions','pct_revenue']:.0f}% of revenue",
    f"Avg month-1 repeat rate across cohorts: {retention[1].mean():.1f}%",
]
(OUT / "key_findings.txt").write_text("\n".join(findings), encoding="utf-8")
print("\n".join(findings))
print("\nRFM segments:\n", seg.to_string())
