"""
STEP 4 - Build an interactive sales dashboard (one HTML file, opens in any browser).

The dashboard has:
  * KPI cards  : revenue, profit, margin, orders, average order value
  * Filters    : Year and Region (everything updates when you change them)
  * Charts     : monthly revenue, revenue by category, top 10 cities, payment-method mix
  * Hover any bar/point to see exact numbers.

How it works: Python pre-aggregates the clean data into small tables, puts them
inside the HTML as JSON, and a little JavaScript re-calculates the numbers
whenever a filter changes. Charts are drawn with Plotly.
Run:  python step4_build_dashboard.py   ->  open outputs/sales_dashboard.html
"""
import json
from pathlib import Path

import pandas as pd
from plotly.offline import get_plotlyjs

BASE = Path(__file__).parent
OUT = BASE / "outputs"
sales = pd.read_csv(OUT / "clean_sales_flat.csv", parse_dates=["order_date"])  # created in step 3
sales["month"] = sales.order_date.dt.strftime("%Y-%m")

line_agg = (sales.groupby(["month", "region", "city", "category", "payment_method"])
            .agg(rev=("net_revenue", "sum"), profit=("profit", "sum"), units=("quantity", "sum"))
            .round(0).reset_index())
order_agg = (sales.groupby(["month", "region"]).agg(orders=("order_id", "nunique")).reset_index())

data = {"lines": line_agg.to_dict(orient="split")["data"], "orders": order_agg.values.tolist(),
        "regions": sorted(sales.region.unique())}

HTML = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>E-Commerce Sales Dashboard</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  :root{--bg:#f6f7f9;--card:#fff;--text:#191919;--muted:#666;--line:#e6e6e6;--blue:#257de0}
  *{box-sizing:border-box} body{margin:0;font-family:Segoe UI,system-ui,sans-serif;background:var(--bg);color:var(--text)}
  header{padding:20px 28px 8px} h1{margin:0;font-size:22px} .sub{color:var(--muted);font-size:13px;margin-top:4px}
  .filters{display:flex;gap:16px;padding:8px 28px 4px;align-items:center;flex-wrap:wrap}
  .filters label{font-size:13px;color:var(--muted)} select{margin-left:6px;padding:6px 10px;border:1px solid #ccc;border-radius:6px;font-size:13px;background:#fff}
  .kpis{display:grid;grid-template-columns:repeat(5,minmax(150px,1fr));gap:14px;padding:14px 28px}
  .kpi{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px}
  .kpi .l{font-size:12px;color:var(--muted);text-transform:uppercase;letter-spacing:.04em}
  .kpi .v{font-size:26px;font-weight:650;margin-top:6px;font-variant-numeric:tabular-nums}
  .grid{display:grid;grid-template-columns:1.4fr 1fr;gap:14px;padding:0 28px 28px}
  .card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
  .card h2{font-size:14px;margin:2px 4px 4px} .chart{height:330px}
  footer{color:var(--muted);font-size:12px;padding:0 28px 24px}
  @media(max-width:900px){.kpis{grid-template-columns:repeat(2,1fr)}.grid{grid-template-columns:1fr}}
</style></head><body>
<header><h1>E-Commerce Sales Dashboard</h1>
<div class="sub">Delivered orders only · net revenue after discounts · Jan 2024 – Dec 2025</div></header>
<div class="filters">
  <label>Year <select id="year"><option value="all">All years</option><option>2024</option><option>2025</option></select></label>
  <label>Region <select id="region"><option value="all">All regions</option></select></label>
</div>
<div class="kpis">
  <div class="kpi"><div class="l">Net revenue</div><div class="v" id="k_rev"></div></div>
  <div class="kpi"><div class="l">Profit</div><div class="v" id="k_profit"></div></div>
  <div class="kpi"><div class="l">Profit margin</div><div class="v" id="k_margin"></div></div>
  <div class="kpi"><div class="l">Orders</div><div class="v" id="k_orders"></div></div>
  <div class="kpi"><div class="l">Avg order value</div><div class="v" id="k_aov"></div></div>
</div>
<div class="grid">
  <div class="card"><h2>Monthly net revenue</h2><div id="c_month" class="chart"></div></div>
  <div class="card"><h2>Revenue by category</h2><div id="c_cat" class="chart"></div></div>
  <div class="card"><h2>Top 10 cities by revenue</h2><div id="c_city" class="chart"></div></div>
  <div class="card"><h2>Revenue share by payment method</h2><div id="c_pay" class="chart"></div></div>
</div>
<footer>Data: simulated e-commerce dataset (6,000 customers, ~20K orders) built for this portfolio project.</footer>
<script>__PLOTLY__</script>
<script>
const D = __DATA__;
const BLUE = "#257de0", MUTED = "#666", GRID = "#eeeeee";
const fmtINR = v => v >= 1e7 ? "₹" + (v/1e7).toFixed(2) + " Cr" : v >= 1e5 ? "₹" + (v/1e5).toFixed(1) + " L" : "₹" + Math.round(v).toLocaleString("en-IN");
const sel = id => document.getElementById(id);
D.regions.forEach(r => sel("region").insertAdjacentHTML("beforeend", `<option>${r}</option>`));
// a fresh layout object for every chart (Plotly edits layouts in place, so never share one)
const layout = (x = {}, y = {}, extra = {}) => ({margin:{l:110,r:30,t:10,b:40}, paper_bgcolor:"#fff", plot_bgcolor:"#fff",
  font:{family:"Segoe UI, system-ui, sans-serif", size:12, color:MUTED}, bargap:0.35, hoverlabel:{bgcolor:"#fff"},
  xaxis:{gridcolor:GRID, zeroline:false, ...x}, yaxis:{gridcolor:GRID, zeroline:false, ...y}, ...extra});
const LAKH = {ticksuffix:" L", tickformat:",.0f"};  // axis values are shown in lakh (1 L = ₹1,00,000)
const cfg = {displayModeBar:false, responsive:true};
const sumBy = (rows, keyIdx, valIdx) => { const m = {}; rows.forEach(r => m[r[keyIdx]] = (m[r[keyIdx]]||0) + r[valIdx]); return m; };

function update(){
  const y = sel("year").value, rg = sel("region").value;
  const ok = (month, region) => (y === "all" || month.startsWith(y)) && (rg === "all" || region === rg);
  // line rows: [month, region, city, category, payment, rev, profit, units]
  const L = D.lines.filter(r => ok(r[0], r[1]));
  const O = D.orders.filter(r => ok(r[0], r[1]));
  const rev = L.reduce((a,r)=>a+r[5],0), profit = L.reduce((a,r)=>a+r[6],0), orders = O.reduce((a,r)=>a+r[2],0);
  sel("k_rev").textContent = fmtINR(rev); sel("k_profit").textContent = fmtINR(profit);
  sel("k_margin").textContent = (100*profit/rev).toFixed(1) + "%";
  sel("k_orders").textContent = orders.toLocaleString("en-IN"); sel("k_aov").textContent = fmtINR(rev/orders);

  const m = sumBy(L,0,5), months = Object.keys(m).sort();
  Plotly.react("c_month", [{x:months, y:months.map(k=>m[k]/1e5), customdata:months.map(k=>m[k]),
    type:"scatter", mode:"lines+markers", line:{color:BLUE,width:2}, marker:{size:8,color:BLUE},
    hovertemplate:"%{x|%b %Y}<br><b>₹%{customdata:,.0f}</b><extra></extra>"}],
    layout({type:"date"}, {...LAKH, rangemode:"tozero"}, {margin:{l:60,r:20,t:10,b:40}, hovermode:"x"}), cfg);

  const c = sumBy(L,3,5), cats = Object.keys(c).sort((a,b)=>c[a]-c[b]);
  Plotly.react("c_cat", [{y:cats, x:cats.map(k=>c[k]/1e5), customdata:cats.map(k=>c[k]), type:"bar",
    orientation:"h", marker:{color:BLUE}, hovertemplate:"%{y}<br><b>₹%{customdata:,.0f}</b><extra></extra>"}],
    layout({...LAKH, type:"linear"}, {type:"category"}), cfg);

  const ct = sumBy(L,2,5), cities = Object.keys(ct).sort((a,b)=>ct[b]-ct[a]).slice(0,10).reverse();
  Plotly.react("c_city", [{y:cities, x:cities.map(k=>ct[k]/1e5), customdata:cities.map(k=>ct[k]), type:"bar",
    orientation:"h", marker:{color:BLUE}, hovertemplate:"%{y}<br><b>₹%{customdata:,.0f}</b><extra></extra>"}],
    layout({...LAKH, type:"linear"}, {type:"category"}), cfg);

  const p = sumBy(L,4,5), pays = Object.keys(p).sort((a,b)=>p[a]-p[b]);
  Plotly.react("c_pay", [{y:pays, x:pays.map(k=>100*p[k]/rev), type:"bar", orientation:"h", marker:{color:BLUE},
    text:pays.map(k=>(100*p[k]/rev).toFixed(1)+"%"), textposition:"outside", cliponaxis:false,
    hovertemplate:"%{y}<br><b>%{x:.1f}%</b> of revenue<extra></extra>"}],
    layout({type:"linear", ticksuffix:"%", range:[0, Math.max(...pays.map(k=>100*p[k]/rev))*1.2]}, {type:"category"}), cfg);
}
sel("year").onchange = update; sel("region").onchange = update; update();
</script></body></html>"""

html = HTML.replace("__DATA__", json.dumps(data, separators=(",", ":"))).replace("__PLOTLY__", get_plotlyjs())
(OUT / "sales_dashboard.html").write_text(html, encoding="utf-8")
print(f"Dashboard saved: {OUT / 'sales_dashboard.html'}  ({len(html)/1e6:.1f} MB)")
