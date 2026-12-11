# Project 1: E-Commerce Sales & Customer Analytics (SQL + Python + Dashboard)

> **In one line:** I took 2 years of messy online-store data, cleaned it, answered 10 business questions with SQL, grouped customers using RFM analysis, measured how many customers come back, and built an interactive sales dashboard.

**Skills shown:** SQL (JOINs, CTEs, window functions), Python (pandas, matplotlib), data cleaning, EDA, KPI reporting, customer segmentation (RFM), cohort retention analysis, dashboarding (Plotly), turning findings into business recommendations.

---

## 1. The problem, in plain words

Imagine you join an Indian online shopping company as a Data Analyst. Your manager asks:

1. How much money are we making, and is it growing?
2. Which products, categories and cities make the most money, and the most **profit**?
3. Do festival sales (Diwali, Oct–Nov) really help?
4. Who are our best customers, and which good customers are about to leave?
5. Do customers come back after their first order?
6. Can I get a dashboard instead of asking you every week?

This project answers all six.

---

## 2. The data

Real company sales data is private, so `generate_data.py` **creates a realistic dataset** with a fixed random seed (you get the same data every time). It copies real-world patterns: festival spikes, growth over time, loyal customers vs one-time buyers, higher cancellations for Cash on Delivery, and different profit margins per category.

It also adds **deliberate dirty data** so the cleaning step has real work to do: duplicate orders, "Bangalore" vs "bengaluru" vs "Bengaluru", blank ages, blank payment methods, and negative quantities.

> Be honest in interviews: *"The dataset is simulated, because real e-commerce data is private. I designed it with real-world patterns and deliberate data-quality problems, so the cleaning, SQL and analysis are the same as on real data."* Interviewers are fine with this. Pretending it is real company data is not.

There are 4 tables, linked like a real database:

```
customers (6,000)          orders (~19,700)              order_items (~30,500)        products (46)
-----------------          ----------------              ---------------------        -------------
customer_id  <-------+     order_id  <---------------+   order_id                     product_id
signup_date          +---- customer_id               +-- product_id ----------------> product_name
city, state, region        order_date                    quantity                     category
gender, age                payment_method                unit_price                   unit_price
                           discount_pct                                               cost_price
                           status (Delivered / Cancelled / Returned)
```

- One **customer** places many **orders**.
- One **order** has one or more **order_items** (products bought).
- Each item points to a **product**, which has a selling price and a cost price (so we can calculate profit).

---

## 3. Folder structure

```
01_ecommerce_sales_analytics/
├── generate_data.py           STEP 0  create the raw CSV files
├── step1_clean_and_load.py    STEP 1  clean the data, load it into a SQLite database
├── sql/business_questions.sql STEP 2  10 business questions written in SQL
├── step2_run_sql.py           STEP 2  runs the SQL, saves each answer as a CSV
├── step3_python_analysis.py   STEP 3  charts + RFM segmentation + cohort retention
├── step4_build_dashboard.py   STEP 4  builds the interactive HTML dashboard
├── run_all.py                 runs steps 0-4 in order
├── data/                      raw CSVs + ecommerce.db (clean database)
└── outputs/
    ├── cleaning_report.txt    what was fixed
    ├── sql_results/           one CSV per SQL question
    ├── charts/                5 PNG charts
    ├── rfm_customer_segments.csv, rfm_segment_summary.csv, cohort_retention.csv
    ├── clean_sales_flat.csv   one clean table, ready for Power BI / Tableau / Excel
    ├── key_findings.txt
    └── sales_dashboard.html   open this in Chrome
```

## 4. How to run it

```bash
pip install -r ../requirements.txt
python run_all.py
```
Then open `outputs/sales_dashboard.html` in your browser. It takes about a minute (most of it is creating the data).

---

## 5. How each step works

### STEP 1: Cleaning (`step1_clean_and_load.py`)

Real data is never clean. This step fixes 6 problems and logs each one to `outputs/cleaning_report.txt`:

| Problem | What we did | Why |
|---|---|---|
| 220 duplicate orders | `drop_duplicates()` | They would count the same sale twice |
| 24 spellings of 15 cities | lower-case, trim spaces, map "Bangalore"/"bengaluru" → "Bengaluru" | Otherwise Bengaluru gets split into 4 cities |
| 90 missing ages | fill with the **median** age (31) | Median is not pulled by extreme values the way the mean is |
| Missing gender / payment | fill with `"Unknown"` | Don't guess, but don't lose the order |
| 40 rows with quantity ≤ 0 | removed | Impossible values, data-entry errors |
| Dates stored as text | converted to dates; added `age_group` | Needed for monthly trends and grouping |

Then it saves the 4 clean tables into **`data/ecommerce.db`**, a SQLite database (a full SQL database stored in one file, with no server to install).

### STEP 2: SQL business questions (`sql/business_questions.sql`)

All revenue numbers use one definition:
- **Net revenue** = quantity × price × (1 − discount%), the money we actually received
- **Profit** = net revenue − quantity × cost price
- Only **Delivered** orders count (cancelled or returned orders bring no money)

| # | Question | SQL skill used |
|---|---|---|
| Q1 | Headline KPIs (revenue, profit, margin, orders, average order value) | 3-table JOIN, CTE (`WITH`), aggregates |
| Q2 | Monthly revenue + month-over-month growth % | `strftime`, **window function `LAG()`** |
| Q3 | 2024 vs 2025 | `GROUP BY` year |
| Q4 | Revenue, profit and margin by category | JOIN + calculated columns |
| Q5 | Top 10 products, ranked | **`RANK() OVER`** |
| Q6 | City revenue + each city's and region's % of total | **`SUM() OVER (PARTITION BY ...)`** |
| Q7 | Payment methods: share, cancel %, return % | conditional aggregation |
| Q8 | Festival vs normal days | `CASE WHEN` |
| Q9 | One-time vs repeat vs loyal customers | CTE + `CASE` buckets |
| Q10 | Best-selling category per age group | **`ROW_NUMBER()`**, "top-1 per group" pattern |

**Simple meanings of the SQL terms:**
- **JOIN**: glue two tables together using a shared column (for example `order_id`).
- **CTE (`WITH ... AS`)**: a temporary named result, so a long query reads like steps.
- **Window function (`OVER`)**: calculates across rows *without* collapsing them. `LAG` looks at the previous row, `RANK` numbers rows, and `SUM() OVER ()` gives the grand total next to every row (so you can compute "% of total").

### STEP 3: Python analysis (`step3_python_analysis.py`)

**A–C. Charts:** monthly revenue trend, category revenue vs margin, cancel/return rate by payment method.

**D. RFM segmentation**, a classic marketing technique. For every customer:
- **R**ecency: how many days since their last order? (recent = good)
- **F**requency: how many orders?
- **M**onetary: how much money did they spend in total?

Each is scored 1–5 using quintiles (the top 20% of customers get a 5, the next 20% get a 4, and so on). Simple rules then turn the scores into names:

| Segment | Rule (simplified) | What marketing should do |
|---|---|---|
| Champions | recent **and** frequent | reward them, early access, referrals |
| Loyal | frequent, a little less recent | loyalty points |
| Loyal (slipping) | used to buy often, not lately | "we miss you" offer |
| At Risk | spent a lot, gone quiet for a long time | personal win-back discount |
| New / Promising | bought recently, only once or twice | welcome series, second-order coupon |
| Needs Attention | average on everything | personalised recommendations |
| Lost / Hibernating | long gone, low spend | cheap re-engagement only |

**E. Cohort retention.** Group customers by the month of their **first** order (that group is a "cohort"). Then for each later month, ask what % of that group ordered again. The heatmap shows whether customers keep coming back.

### STEP 4: Dashboard (`step4_build_dashboard.py`)

Python first shrinks the data into small summary tables and puts them inside one HTML file together with the Plotly chart library. A short JavaScript function recalculates everything when you change the **Year** or **Region** filter. You get KPI cards, a monthly trend, categories, top cities and payment mix, and you can hover over any bar to see exact numbers. It works offline, with no server needed.

---

## 6. Key findings (from the actual output)

| Finding | Number |
|---|---|
| Total net revenue (2 years) | **₹4.0 crore**, profit margin **20.8%** |
| Growth 2024 → 2025 | **+67%** |
| Festival days vs normal days | **+56%** revenue per day |
| Electronics: #1 in revenue but... | only **7.1%** margin (Fashion: 36.4%, Beauty: 42%) |
| Grocery margin after discounts | **1.7%**, nearly break-even |
| Cash on Delivery failed orders (cancelled + returned) | **22.6%** vs **10.2%** for prepaid methods |
| Champions (RFM) | **24%** of customers bring **48%** of revenue |
| Top city | Bengaluru, **15.6%** of revenue |

## 7. Recommendations (what I would tell the manager)

1. **Push prepaid payment.** Offer a small UPI cashback to COD users. COD orders fail more than twice as often, which wastes shipping cost.
2. **Check discount levels on Electronics and Grocery.** They bring revenue but almost no profit. Grow Fashion and Beauty, where margins are 36–42%.
3. **Protect the Champions.** A quarter of customers bring half the revenue, so a loyalty programme is cheap insurance.
4. **Run a win-back campaign** for "At Risk" customers: they spent a lot before and are the easiest money to recover.
5. **Plan stock and staff for Oct–Nov.** Daily revenue jumps by more than half.

---

## 8. Interview questions you should be ready for

- **"Why median and not mean for age?"** The median ignores extreme values, so a few wrong ages can't pull it.
- **"Difference between `RANK`, `DENSE_RANK`, `ROW_NUMBER`?"** For ties: RANK gives 1,1,3; DENSE_RANK gives 1,1,2; ROW_NUMBER gives 1,2,3. I used ROW_NUMBER for "top 1 per group" so there is exactly one winner.
- **"`WHERE` vs `HAVING`?"** WHERE filters rows *before* grouping; HAVING filters groups *after* `GROUP BY`.
- **"Why only Delivered orders in revenue?"** Cancelled or returned orders don't bring money. Counting them overstates revenue.
- **"How did you choose RFM scores?"** Quintiles, so each score holds 20% of customers. Frequency is ranked first because many customers have the same number of orders.
- **"What would you do next?"** Connect the dashboard to a live database, add a churn model for the "At Risk" group (see Project 2), and A/B test the COD cashback idea (see Project 3).

## 9. Ideas to extend it (optional)
- Load `outputs/clean_sales_flat.csv` into **Power BI** or **Tableau** and rebuild the dashboard. Recruiters love seeing Power BI.
- Add a sales **forecast** for next quarter (for example with Prophet or ARIMA).
- Upload the project to GitHub with a screenshot of the dashboard in this README.
