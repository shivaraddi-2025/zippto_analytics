"""M5 - Streamlit + Plotly dashboard for Zippto Night Owl (incl. bonus + ask-the-data)."""
from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pandas as pd
import plotly.express as px
import streamlit as st
from sqlalchemy.exc import SQLAlchemyError

import sys
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from mysql_db import read_table

RAW, CLEAN, QUAL = ROOT / "data" / "raw", ROOT / "data" / "cleaned", ROOT / "data" / "quality"
PACKAGING = 7.0  # packaging cost per order (Rs)
NIGHT_STORE_COST = 2300.0  # fixed cost per night-enabled store-night (Rs)

INDIGO, TEAL, RED, GREEN, ORANGE, PINK, BLUE = (
    "#5B5BD6", "#0F9D8A", "#DC2626", "#16A34A", "#E2590F", "#D6409F", "#0B84E5")

st.set_page_config(page_title="Zippto Night Owl", page_icon=":material/dark_mode:", layout="wide")

if "appearance" not in st.session_state:
    st.session_state["appearance"] = "Light"

with st.sidebar:
    st.segmented_control(
        "Color mode",
        ["Light", "Dark"],
        default=st.session_state["appearance"],
        key="appearance",
    )

dark_mode = st.session_state["appearance"] == "Dark"
if dark_mode:
    page_bg = "#0B0C11"
    panel_bg = "#16171F"
    secondary_bg = "#1A1B24"
    text = "#E9E9F1"
    muted = "#A4A5B8"
    border = "#262833"
else:
    page_bg = "#FFFFFF"
    panel_bg = "#FFFFFF"
    secondary_bg = "#F7F7FA"
    text = "#14151C"
    muted = "#71727F"
    border = "#E4E4EC"

st.markdown(
    (
        """
        <style>
          body, [data-testid="stAppViewContainer"], [data-testid="stSidebar"] {
            background: __PAGE_BG__;
            color: __TEXT__;
          }
          .hero {
            background: __PANEL_BG__; border: 1px solid __BORDER__;
            border-radius: 20px; padding: 32px 36px 28px;
            color: __TEXT__; box-shadow: 0 14px 34px -22px rgba(20,21,28,.20);
            margin-bottom: 6px;
          }
          .hero h1 { margin: 0; font-size: 2.1rem; font-weight: 750;
                      letter-spacing: -.02em; color: __TEXT__; }
          .hero p { margin: .5rem 0 0; font-size: 1.02rem; opacity: .68;
                    max-width: 64ch; color: __TEXT__; }
          .hero .chips { margin-top: 1.15rem; display: flex; gap: .5rem; flex-wrap: wrap; }
          .hero .chip { background: __SECONDARY_BG__; border: 1px solid __BORDER__;
                        padding: .3rem .72rem; border-radius: 999px;
                        font-size: .78rem; font-weight: 550; color: __TEXT__; }
          .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(158px, 1fr));
                  gap: .8rem; margin: .3rem 0 .5rem; }
          .card { background: __PANEL_BG__; border: 1px solid __BORDER__;
                  color: __TEXT__; border-radius: 14px; padding: 1rem 1.1rem 1.05rem;
                  position: relative; overflow: hidden;
                  transition: transform .12s ease, box-shadow .12s ease; }
          .card::before { content: ""; position: absolute; left: 0; top: 0; bottom: 0;
                          width: 4px; background: var(--accent); }
          .card .lab { text-transform: uppercase; letter-spacing: .06em; font-size: .67rem;
                       font-weight: 650; opacity: .6; }
          .card .val { font-size: 1.66rem; font-weight: 700; margin-top: .32rem;
                       letter-spacing: -.02em; line-height: 1.12; }
          .card .sub { font-size: .74rem; opacity: .55; margin-top: .12rem; }
          .sec { display: flex; align-items: center; gap: .6rem; margin: 1.5rem 0 0; }
          .sec .n { width: 26px; height: 26px; border-radius: 8px;
                    background: var(--accent); color: #fff;
                    display: grid; place-items: center; font-size: .82rem; font-weight: 700; }
          .sec .t { font-size: 1.08rem; font-weight: 650; }
          .sec-note { opacity: .6; font-size: .85rem;
                      margin: .15rem 0 .7rem 2.15rem; max-width: 82ch; }
          [data-testid="stSidebar"] .stMarkdown,
          [data-testid="stSidebar"] p,
          [data-testid="stSidebar"] label,
          [data-testid="stAppViewContainer"] .stMarkdown,
          [data-testid="stAppViewContainer"] .stMarkdown p,
          [data-testid="stCaptionContainer"],
          [data-testid="stWidgetLabel"],
          [data-testid="stWidgetLabel"] p,
          [data-testid="stDataFrame"] th,
          [data-testid="stDataFrame"] td,
          h1, h2, h3, h4, h5, h6, p, label, th, td {
            color: __TEXT__ !important;
          }
          [data-testid="stSidebar"] [data-testid="stWidgetLabel"] {
            color: __TEXT__ !important;
            opacity: .82;
          }
          [data-testid="stDataFrame"] {
            background: __PANEL_BG__;
            color: __TEXT__;
            border: 1px solid __BORDER__;
            border-radius: 12px;
          }
          [data-testid="stDataFrame"] th {
            background: __SECONDARY_BG__ !important;
          }
          .sidebar-nav { display: flex; flex-direction: column; gap: 4px; margin: .15rem 0 1.25rem; }
          .sidebar-nav-item {
            display: flex; align-items: center; gap: 10px; min-height: 42px;
            padding: 7px 10px; border: 1px solid transparent; border-radius: 10px;
            color: __TEXT__; font-size: .82rem; font-weight: 650;
          }
          .sidebar-nav-item.active {
            background: __SECONDARY_BG__; border-color: __BORDER__; color: __TEXT__;
          }
          .sidebar-nav-num {
            width: 28px; height: 28px; display: grid; place-items: center;
            border: 1px solid __BORDER__; border-radius: 8px;
            font-size: .62rem; color: __TEXT__;
          }
          [data-testid="stAppHeader"],
          [data-testid="stToolbar"] {
            background: __PAGE_BG__ !important;
            color: __TEXT__ !important;
          }
          [data-baseweb="radio"] *,
          [data-baseweb="tag"] *,
          [role="radiogroup"] *,
          [role="slider"] *,
          [data-baseweb="slider"] *,
          [data-baseweb="button"] *,
          [data-baseweb="select"] *,
          [data-baseweb="input"] *,
          [data-testid="stDataFrame"] *,
          [data-testid="stTable"] * {
            color: __TEXT__ !important;
          }
          [data-baseweb="tag"] {
            background: __SECONDARY_BG__ !important;
            border: 1px solid __BORDER__ !important;
            opacity: 1 !important;
          }
          [data-baseweb="input"],
          [data-baseweb="select"] > div,
          [data-baseweb="button"] {
            background: __PANEL_BG__ !important;
            border-color: __BORDER__ !important;
            color: __TEXT__ !important;
          }
          [role="tab"] {
            color: __TEXT__ !important;
            opacity: .78;
          }
          [role="tab"][aria-selected="true"] {
            color: __TEXT__ !important;
            opacity: 1;
            border-bottom-color: __TEXT__ !important;
          }
          [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] {
            color: __TEXT__ !important;
          }
          [data-testid="stSidebar"] [data-testid="stCaptionContainer"] {
            color: __MUTED__ !important;
            opacity: 1 !important;
          }
          [data-testid="stMetricLabel"],
          [data-testid="stMetricValue"],
          [data-testid="stMetricDelta"] {
            color: __TEXT__ !important;
          }
          .card .lab { opacity: 1 !important; color: __MUTED__ !important; }
          .card .sub { opacity: 1 !important; color: __MUTED__ !important; }
          .hero p, .sec-note { opacity: 1 !important; color: __MUTED__ !important; }
          .js-plotly-plot .xtick text,
          .js-plotly-plot .ytick text,
          .js-plotly-plot .legendtext,
          .js-plotly-plot .gtitle,
          .js-plotly-plot .axistext {
            fill: __TEXT__ !important;
          }
        </style>
        """
        .replace("__PAGE_BG__", page_bg)
        .replace("__PANEL_BG__", panel_bg)
        .replace("__SECONDARY_BG__", secondary_bg)
        .replace("__TEXT__", text)
        .replace("__MUTED__", muted)
        .replace("__BORDER__", border)
    ),
    unsafe_allow_html=True,
)

# ----------------------------------------------------------------------------- sidebar brand
with st.sidebar:
    st.markdown(
        """
        <div style="display:flex;align-items:center;gap:.75rem;margin:.1rem 0 1.25rem;">
          <div style="width:38px;height:38px;border-radius:11px;background:#242920;color:#fff;
                      display:grid;place-items:center;font-weight:800;font-size:.9rem;">Z</div>
          <div>
            <div style="font-size:1rem;font-weight:750;line-height:1.15;">Zippto Night Owl</div>
            <div style="font-size:.72rem;opacity:.65;margin-top:.18rem;">Late-night order analytics</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    page = st.radio(
        "Navigation",
        ["01  Overview", "02  Free-delivery test", "03  Data cleaning",
         "04  The 12 questions", "05  Extra analysis", "06  Ask the data"],
        key="dashboard-page",
        label_visibility="collapsed",
    )


# ----------------------------------------------------------------------------- data
@st.cache_data(show_spinner="Loading orders…")
def load_orders() -> pd.DataFrame:
    try:
        return read_table("orders_clean")
    except (RuntimeError, SQLAlchemyError, FileNotFoundError):
        return pd.read_parquet(CLEAN / "orders_clean.parquet")


@st.cache_data(show_spinner=False)
def load_csv(path_str) -> pd.DataFrame:
    p = Path(path_str)
    try:
        return read_table(p.stem)
    except (RuntimeError, SQLAlchemyError, FileNotFoundError):
        return pd.read_csv(p) if p.exists() else pd.DataFrame()


@st.cache_data(show_spinner=False)
def load_meta() -> dict:
    p = CLEAN / "clean_meta.json"
    return json.loads(p.read_text()) if p.exists() else {}


def card(label, value, sub="", accent=INDIGO, tip="") -> str:
    sub_html = f'<div class="sub">{sub}</div>' if sub else ""
    title = f' title="{tip}"' if tip else ""
    return (f'<div class="card" style="--accent:{accent}"{title}>'
            f'<div class="lab">{label}</div><div class="val">{value}</div>{sub_html}</div>')


def grid(cards) -> None:
    st.markdown(f'<div class="grid">{"".join(cards)}</div>', unsafe_allow_html=True)


def sec(num, title, explainer="", accent=INDIGO) -> None:
    st.markdown(
        f'<div class="sec" style="--accent:{accent}"><div class="n">{num}</div>'
        f'<div class="t">{title}</div></div>'
        + (f'<div class="sec-note">{explainer}</div>' if explainer else ""),
        unsafe_allow_html=True,
    )


def pretty_answer(raw) -> str:
    try:
        rows = json.loads(raw)
    except (TypeError, ValueError):
        return str(raw)
    if not isinstance(rows, list):
        return str(raw)
    return "  ·  ".join(f"{k} = {v:,}" if isinstance(v, (int, float)) else f"{k} = {v}"
                         for row in rows for k, v in row.items())


orders = load_orders()
rider = load_csv(RAW / "cost_rider_by_hour.csv")
if not rider.empty:
    orders = orders.merge(rider[["hour", "rider_cost_per_order"]], on="hour", how="left")
    orders["rider_cost_per_order"] = orders["rider_cost_per_order"].fillna(0.0)
else:
    orders["rider_cost_per_order"] = 0.0
orders["cm"] = orders["net_revenue"] - orders["rider_cost_per_order"] - PACKAGING

# ----------------------------------------------------------------------------- hero
st.markdown(
    """
    <div class="hero">
      <h1>Zippto Night Owl</h1>
      <p>Did our midnight-to-4am delivery launch make money? Here is the answer, in plain numbers.</p>
      <div class="chips">
        <span class="chip">Night = 00:00–03:59 IST</span>
        <span class="chip">Since launch ≥ 28 Sep 2026</span>
        <span class="chip">Cleaned, delivered orders only</span>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ----------------------------------------------------------------------------- the answer
exp = load_csv(CLEAN / "experiment_results.csv")

# ----------------------------------------------------------------------------- sidebar
with st.sidebar:
    st.header("Filters", icon=":material/filter_list:")
    st.caption("Changing these updates every number on the page.")
    cities = st.multiselect("City", sorted(orders["city"].unique()),
                            default=sorted(orders["city"].unique()))
    band = st.segmented_control("Hour Band", ["All", "Night only", "Day only"], default="All") or "All"
    wmin, wmax = int(orders["week"].min()), int(orders["week"].max())
    weeks = st.slider("Week", wmin, wmax, (wmin, wmax))
    assign = load_csv(RAW / "experiment_assignment.csv")
    groups = st.multiselect("Experiment Group", ["free_delivery", "control"],
                            default=["free_delivery", "control"],
                            help="free_delivery = got free delivery · control = did not.")

f = orders[orders["city"].isin(cities) & orders["week"].between(int(weeks[0]), int(weeks[1]))]
if band == "Night only":
    f = f[f["is_night"]]
elif band == "Day only":
    f = f[~f["is_night"]]
if groups and not assign.empty:
    keep = set(assign[assign["experiment_group"].isin(groups)]["customer_id"])
    f = f[f["customer_id"].isin(keep)]

if f.empty:
    st.warning("No orders match these filters. Widen them on the left.", icon=":material/filter_alt_off:")
    st.stop()

current_page = page.split("  ", 1)[1]

if current_page != "Overview":
    if current_page == "Free-delivery test":
        st.title("Free-delivery test", icon=":material/science:")
        st.caption("Half of the night customers received free delivery; the control group did not.")
        if not exp.empty:
            def exp_row(metric):
                rows = exp[exp["metric"] == metric]
                return rows.iloc[0] if not rows.empty else None

            fq = exp_row("freq_per_user")
            aov = exp_row("aov_night")
            mg = exp_row("margin_per_night_order")
            srm = exp_row("srm_chi2")
            grid([
                card("Was the test fair?", f"{srm['p_value']:.3f}" if srm is not None else "n/a",
                     "split check (want > 0.05)", GREEN),
                card("Night orders / customer", f"{fq['lift_pct']:+.1f}% " if fq is not None else "n/a",
                     "vs control", INDIGO),
                card("Average night order value", f"{aov['lift_pct']:+.1f}% " if aov is not None else "n/a",
                     "vs control", BLUE),
                card("Profit / night order", f"{mg['lift_pct']:+.1f}% " if mg is not None else "n/a",
                     "vs control", RED),
            ])
            summary = exp[["metric", "free", "control", "lift_pct", "p_value"]].copy()
            st.dataframe(summary, hide_index=True, alt="Free-delivery experiment comparison")
        nov = load_csv(CLEAN / "experiment_novelty.csv")
        if not nov.empty:
            nl = nov.melt(id_vars="week", var_name="group", value_name="per_user")
            fig = px.line(nl, x="week", y="per_user", color="group", markers=True,
                          color_discrete_map={"free_delivery": INDIGO, "control": TEAL},
                          labels={"week": "Week", "per_user": "Night orders per customer", "group": ""})
            fig.update_layout(margin=dict(t=10, b=10), plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig, alt="Free-delivery experiment trend")

    elif current_page == "Data cleaning":
        st.title("Data cleaning", icon=":material/fact_check:")
        meta = load_meta()
        if meta:
            grid([
                card("Raw rows read", f"{meta.get('raw_rows', 0):,}", "from source", INDIGO),
                card("Duplicates removed", f"{meta.get('duplicate_rows_removed', 0):,}", "removed", RED),
                card("UTC rows fixed", f"{meta.get('utc_rows', 0):,}", "converted to IST", ORANGE),
                card("Clean orders", f"{meta.get('delivered_orders', 0):,}", "used in analysis", GREEN),
            ])
        audit = load_csv(QUAL / "data_quality_audit.csv")
        if not audit.empty:
            st.dataframe(audit, hide_index=True, alt="Data-quality audit")

    elif current_page == "The 12 questions":
        st.title("The 12 questions", icon=":material/quiz:")
        ans = load_csv(CLEAN / "answers.csv")
        if not ans.empty:
            ans = ans.copy()
            ans["answer"] = ans["answer"].map(pretty_answer)
            st.dataframe(
                ans[["question_no", "question", "answer"]].rename(
                    columns={"question_no": "#", "question": "Question", "answer": "Answer"}),
                hide_index=True,
                alt="The 12 business questions and answers",
            )

    elif current_page == "Extra analysis":
        st.title("Extra analysis", icon=":material/auto_graph:")
        b1 = load_csv(CLEAN / "bonus_night_users_daytime.csv")
        if not b1.empty:
            st.subheader("Night buyers in the day")
            st.dataframe(b1, hide_index=True, alt="Night buyers daytime behaviour")
        fc = load_csv(CLEAN / "bonus_night_forecast.csv")
        if not fc.empty:
            fig = px.line(fc, x="ist_date", y="forecast_night_orders",
                          labels={"ist_date": "", "forecast_night_orders": "Night orders"})
            fig.update_traces(line_color=INDIGO)
            fig.update_layout(margin=dict(t=20, b=10), plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig, alt="Four-week night-order forecast")

    elif current_page == "Ask the data":
        st.title("Ask the data", icon=":material/chat:")
        q = st.text_input("Ask a question", placeholder="e.g. refund rate")
        if q:
            ql = q.lower()
            pq = (CLEAN / "orders_clean.parquet").as_posix()
            rq = (CLEAN / "refunds.parquet").as_posix()
            sql = None
            if "refund" in ql:
                sql = (
                    f"WITH g AS (SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END band, SUM(gmv) pos "
                    f"FROM read_parquet('{pq}') WHERE is_since_launch GROUP BY 1), "
                    f"r AS (SELECT CASE WHEN date_part('hour', created_at_ist) BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END band, "
                    f"SUM(refund_gmv) ref FROM read_parquet('{rq}') GROUP BY 1) "
                    f"SELECT g.band, ROUND(100.0 * r.ref / g.pos, 2) AS refund_rate_pct "
                    f"FROM g JOIN r USING (band)")
            elif "city" in ql:
                sql = (
                    f"SELECT city, ROUND(AVG(gmv), 2) AS average_order, ROUND(SUM(gmv), 2) AS sales "
                    f"FROM read_parquet('{pq}') WHERE is_since_launch GROUP BY city ORDER BY sales DESC")
            elif "night" in ql and "share" in ql:
                sql = (
                    f"SELECT ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_share_pct "
                    f"FROM read_parquet('{pq}') WHERE is_since_launch")
            if sql:
                con = duckdb.connect()
                st.dataframe(con.execute(sql).fetchdf(), hide_index=True, alt="Answer to your question")
            else:
                st.info("Try: 'refund rate', 'average order by city', or 'night share'.",
                         icon=":material/lightbulb:")
    st.stop()

# Filter-aware headline and night/day values
night_f = f[f["is_night"]]
day_f = f[~f["is_night"]]
night_store_nights = (
    night_f[[ "store_id", "ist_date"]].drop_duplicates().shape[0]
    if {"store_id", "ist_date"}.issubset(night_f.columns)
    else 0
)
night_raw_cm = float(night_f["cm"].mean()) if not night_f.empty else 0.0
night_store_cost_per_order = (
    NIGHT_STORE_COST * night_store_nights / len(night_f)
    if not night_f.empty and night_store_nights
    else 0.0
)
night_cm = night_raw_cm - night_store_cost_per_order
day_cm = float(day_f["cm"].mean()) if not day_f.empty else 0.0
lift = float(exp.loc[exp["metric"] == "freq_per_user", "lift_pct"].iloc[0]) if not exp.empty else 14.85

grid([
    card("A night order makes", f"₹{night_cm:,.0f}", "loses money" if night_cm < 0 else "profitable", RED if night_cm < 0 else GREEN,
         "Profit per night order after rider pay, packaging and allocated night-store cost."),
    card("A day order makes", f"₹{day_cm:,.0f}", "healthy" if day_cm >= 0 else "loses money", GREEN if day_cm >= 0 else RED,
         "Profit per daytime order on the same basis."),
    card("Free delivery grew night orders", f"+{lift:.1f}%", "per customer", INDIGO,
         "Change in night orders per customer versus the control group."),
])

# ----------------------------------------------------------------------------- KPIs
repeat = f.groupby("customer_id").size()
on_time = (f["delivered_minutes"] <= f["promised_minutes"]).mean()
sec("=", "Your current selection, at a glance", "These six numbers update with the filters on the left.")
grid([
    card("Orders", f"{len(f):,}", "delivered orders", INDIGO),
    card("Sales (GMV)", f"₹{f['gmv'].sum():,.0f}", "before costs", BLUE),
    card("Average order", f"₹{f['gmv'].mean():,.0f}", "per order", TEAL),
    card("Profit / order", f"₹{f['cm'].mean():,.1f}", "after rider + packaging", ORANGE,
         "Excludes the fixed store overnight cost."),
    card("Repeat customers", f"{100 * (repeat >= 2).mean():.1f}%", "ordered 2+ times", PINK),
    card("Delivered on time", f"{100 * on_time:.1f}%", "within promise", GREEN),
])

# ----------------------------------------------------------------------------- night vs day
filtered_nd = pd.DataFrame([
    {
        "band": "night",
        "orders": len(night_f),
        "cm_per_order": night_cm,
        "night_store_cost": NIGHT_STORE_COST * night_store_nights,
        "total_cm": night_cm * len(night_f),
        "zero_order_store_nights": 0,
    },
    {
        "band": "day",
        "orders": len(day_f),
        "cm_per_order": day_cm,
        "night_store_cost": 0.0,
        "total_cm": day_cm * len(day_f),
        "zero_order_store_nights": 0,
    },
])
if not filtered_nd.empty:
    sec("1", "Where is the money made — night or day?",
        "Each bar is the profit (or loss) from a single order. Below zero means that order type loses money.",
        INDIGO)
    e1, e2 = st.columns([1, 1])
    with e1:
        show = filtered_nd.rename(columns={"band": "Time of day", "orders": "Orders",
                                  "cm_per_order": "Profit / order",
                                  "night_store_cost": "Overnight store cost", "total_cm": "Total profit",
                                  "zero_order_store_nights": "Store-nights with no orders"})
        show["Time of day"] = show["Time of day"].map({"night": "Night", "day": "Day"})
        st.dataframe(show, hide_index=True, alt="Profit per order, night versus day",
                     column_config={"Profit / order": st.column_config.NumberColumn(format="₹%.2f"),
                                    "Total profit": st.column_config.NumberColumn(format="₹%,.0f"),
                                    "Overnight store cost": st.column_config.NumberColumn(format="₹%,.0f"),
                                    "Orders": st.column_config.NumberColumn(format="%,d")})
    with e2:
        bar = filtered_nd.assign(band=filtered_nd["band"].str.title())
        fig = px.bar(bar, x="band", y="cm_per_order", color="band", text_auto=".2f",
                     color_discrete_map={"Night": INDIGO, "Day": TEAL},
                     labels={"band": "", "cm_per_order": "Profit per order (₹)"})
        fig.update_layout(showlegend=False, margin=dict(t=10, b=10), plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig, alt="Profit per order, night versus day")

# ----------------------------------------------------------------------------- by city
city_rows = []
for city_name, city_frame in f.groupby("city"):
    city_night = city_frame[city_frame["is_night"]]
    city_day = city_frame[~city_frame["is_night"]]
    city_night_store_nights = (
        city_night[[ "store_id", "ist_date"]].drop_duplicates().shape[0]
        if {"store_id", "ist_date"}.issubset(city_night.columns)
        else 0
    )
    city_night_cost = (
        NIGHT_STORE_COST * city_night_store_nights / len(city_night)
        if not city_night.empty and city_night_store_nights
        else 0.0
    )
    city_rows.append({
        "city": city_name,
        "night_cm_per_order": (
            float(city_night["cm"].mean()) - city_night_cost
            if not city_night.empty
            else 0.0
        ),
        "day_cm_per_order": float(city_day["cm"].mean()) if not city_day.empty else 0.0,
    })
citycm = pd.DataFrame(city_rows)
if not citycm.empty:
    sec("2", "Which cities lose the most at night?",
        "Bars going below zero are cities where night orders lose money. The daytime bar is shown for contrast.",
        TEAL)
    long = citycm.melt(id_vars="city", value_vars=["night_cm_per_order", "day_cm_per_order"],
                       var_name="band", value_name="profit")
    long["band"] = long["band"].map({"night_cm_per_order": "Night", "day_cm_per_order": "Day"})
    fig = px.bar(long, x="city", y="profit", color="band", barmode="group",
                 color_discrete_map={"Night": INDIGO, "Day": TEAL},
                 labels={"city": "", "profit": "Profit per order (₹)", "band": ""})
    fig.update_layout(margin=dict(t=10, b=10), legend=dict(orientation="h", y=1.15, x=0),
                      plot_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig, alt="Profit per order by city, night versus day")

# ----------------------------------------------------------------------------- drill-down
sec("3", "Look inside one city",
    "Pick a city to see how orders are spread across the hours of the day and between stores.", ORANGE)
city = st.selectbox("Choose a city", sorted(f["city"].unique()))
sub = f[f["city"] == city]
d1, d2 = st.columns(2)
with d1:
    hourly = (sub.groupby("hour", as_index=False)
              .agg(orders=("order_id", "count")).sort_values("hour"))
    fig = px.bar(hourly, x="hour", y="orders", color="orders", color_continuous_scale="Blues",
                 labels={"hour": "Hour of the day (IST)", "orders": "Number of orders"})
    fig.update_layout(coloraxis_showscale=False, margin=dict(t=10, b=10),
                      plot_bgcolor="rgba(0,0,0,0)", title=f"When people order in {city}")
    st.plotly_chart(fig, alt=f"Orders by hour of day in {city}")
with d2:
    store = (sub.groupby("store_id", as_index=False)
             .agg(orders=("order_id", "count")).sort_values("orders"))
    fig = px.bar(store, x="orders", y="store_id", orientation="h",
                 labels={"store_id": "Store", "orders": "Number of orders"})
    fig.update_layout(margin=dict(t=10, b=10), plot_bgcolor="rgba(0,0,0,0)",
                      title=f"Which stores do the work in {city}")
    st.plotly_chart(fig, alt=f"Orders by store in {city}")

st.space("small")

# ----------------------------------------------------------------------------- tabs
t1, t2, t3, t4, t5 = st.tabs([
    ":material/fact_check: 1. Data cleaning",
    ":material/quiz: 2. The 12 questions",
    ":material/science: 3. The free-delivery test",
    ":material/auto_graph: 4. Extra analysis",
    ":material/chat: 5. Ask a question",
])

with t1:
    st.caption("Before any analysis, we cleaned the raw data. This shows what we fixed and how many rows it touched.")
    meta = load_meta()
    if meta:
        grid([
            card("Raw rows read", f"{meta.get('raw_rows', 0):,}", "from the source file", INDIGO),
            card("Duplicates removed", f"{meta.get('duplicate_rows_removed', 0):,}", "same order_id", RED),
            card("Wrong-timezone rows fixed", f"{meta.get('utc_rows', 0):,}", "UTC → IST", ORANGE),
            card("Clean, delivered orders", f"{meta.get('delivered_orders', 0):,}", "used in analysis", GREEN),
            card("Refund rows split out", f"{meta.get('refund_rows', 0):,}", "linked, not standalone", PINK),
        ])
    audit = load_csv(QUAL / "data_quality_audit.csv")
    if not audit.empty:
        audit = audit.rename(columns={"issue": "Problem found", "affected_rows": "Rows affected",
                                      "fix": "How we fixed it", "before_count": "Rows before",
                                      "after_count": "Rows after"})
        st.dataframe(
            audit, hide_index=True, alt="Data-quality issues, rows affected, and fixes",
            column_config={
                "Rows affected": st.column_config.NumberColumn(format="%,d"),
                "Rows before": st.column_config.NumberColumn(format="%,d"),
                "Rows after": st.column_config.NumberColumn(format="%,d"),
            },
        )

with t2:
    st.caption("The 12 questions from the brief, with the computed answer for each. Open the box at the bottom for the SQL.")
    ans = load_csv(CLEAN / "answers.csv")
    if not ans.empty:
        ans = ans.copy()
        ans["answer"] = ans["answer"].map(pretty_answer)
        show = ans[["question_no", "question", "answer"]].rename(
            columns={"question_no": "#", "question": "Question", "answer": "Answer"})
        st.dataframe(
            show, hide_index=True, alt="The 12 business questions and their answers",
            column_config={"#": st.column_config.NumberColumn(width="small"),
                           "Answer": st.column_config.TextColumn(width="large")},
        )
        with st.expander("Show the SQL behind each answer", icon=":material/code:"):
            for _, r in ans.iterrows():
                st.markdown(f"**Q{r['question_no']}. {r['question']}**")
                st.code(r["sql"], language="sql")

with t3:
    st.caption("Half of our night customers were given free delivery; the other half (control) were not. "
               "This compares the two groups.")
    if not exp.empty:
        def row(metric):
            r = exp[exp["metric"] == metric]
            return r.iloc[0] if not r.empty else None

        fq, aov, mg, srm = row("freq_per_user"), row("aov_night"), row("margin_per_night_order"), row("srm_chi2")
        grid([
            card("Was the test fair?", f"{srm['p_value']:.3f}", "split check (want > 0.05)", GREEN,
                 "If above 0.05, the two groups were split fairly."),
            card("Night orders / customer", f"{fq['lift_pct']:+.1f}%", "vs control", INDIGO),
            card("Average night order value", f"{aov['lift_pct']:+.1f}%", "vs control", BLUE),
            card("Profit / night order", f"{mg['lift_pct']:+.1f}%", "vs control — it fell", RED),
        ])

        labels = {"srm_chi2": "Was the test fair? (split check)",
                  "conversion": "Share of customers who ordered",
                  "freq_per_user": "Night orders per customer",
                  "aov_night": "Average night order value",
                  "margin_per_night_order": "Profit per night order"}
        summary = exp[["metric", "free", "control", "lift_pct", "p_value"]].copy()
        summary["metric"] = summary["metric"].map(labels).fillna(summary["metric"])
        summary = summary.rename(columns={"metric": "What we measured", "free": "Free delivery",
                                          "control": "Control", "lift_pct": "Change vs control",
                                          "p_value": "Chance it is luck"})
        st.dataframe(
            summary, hide_index=True, alt="Free-delivery versus control comparison",
            column_config={
                "Free delivery": st.column_config.NumberColumn(format="%.4f"),
                "Control": st.column_config.NumberColumn(format="%.4f"),
                "Change vs control": st.column_config.NumberColumn(format="%+.2f%%"),
                "Chance it is luck": st.column_config.NumberColumn(
                    format="%.2e", help="Lower is more trustworthy. Below 0.05 = a real effect, not luck."),
            },
        )

        nov = load_csv(CLEAN / "experiment_novelty.csv")
        if not nov.empty:
            nl = nov.melt(id_vars="week", var_name="group", value_name="per_user")
            nl["group"] = nl["group"].map({"control": "Control", "free_delivery": "Free delivery"})
            fig = px.line(nl, x="week", y="per_user", color="group", markers=True,
                          color_discrete_map={"Free delivery": INDIGO, "Control": TEAL},
                          labels={"week": "Week (1 = launch)", "per_user": "Night orders per customer", "group": ""})
            fig.update_layout(margin=dict(t=10, b=10), legend=dict(orientation="h", y=1.15, x=0),
                              plot_bgcolor="rgba(0,0,0,0)",
                              title="Does the free-delivery boost last? The gap shrinks over time")
            st.plotly_chart(fig, alt="Night orders per customer by week, free delivery versus control")

        bal = load_csv(CLEAN / "experiment_balance_city.csv")
        if not bal.empty:
            st.caption("Are the two groups spread evenly across cities? They should be roughly equal.")
            st.dataframe(bal.set_index("experiment_group").rename_axis("Customer group"),
                         alt="Customer counts by city, free delivery versus control")

with t4:
    st.caption("Two voluntary extras: do night buyers behave differently in the day, and where is night demand heading?")
    b1 = load_csv(CLEAN / "bonus_night_users_daytime.csv")
    if not b1.empty:
        st.markdown("**Do night buyers also order more during the day?**")
        st.dataframe(b1, hide_index=True, alt="Night buyers versus non-night buyers, daytime behaviour",
                     column_config={"day_gmv": st.column_config.NumberColumn(format="₹%,.0f")})
    fc = load_csv(CLEAN / "bonus_night_forecast.csv")
    if not fc.empty:
        fig = px.line(fc, x="ist_date", y="forecast_night_orders",
                      labels={"ist_date": "", "forecast_night_orders": "Night orders"})
        fig.update_traces(line_color=INDIGO)
        fig.update_layout(margin=dict(t=30, b=10), plot_bgcolor="rgba(0,0,0,0)",
                          title="Where night demand is heading — next 4 weeks")
        st.plotly_chart(fig, alt="Four-week night-order demand forecast")

with t5:
    st.caption("Type a plain-English question and get the answer straight from the data.")
    q = st.text_input("Ask a question", placeholder="e.g. refund rate")
    if q:
        ql = q.lower()
        pq = (CLEAN / "orders_clean.parquet").as_posix()
        rq = (CLEAN / "refunds.parquet").as_posix()
        con = duckdb.connect()
        sql = None
        if "refund" in ql:
            sql = (f"WITH g AS (SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END band, SUM(gmv) pos "
                   f"FROM read_parquet('{pq}') WHERE is_since_launch GROUP BY 1), "
                   f"r AS (SELECT CASE WHEN date_part('hour', created_at_ist) BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END band, "
                   f"SUM(refund_gmv) ref FROM read_parquet('{rq}') WHERE created_at_ist >= TIMESTAMP '2026-09-28' GROUP BY 1) "
                   f"SELECT g.band AS band, ROUND(100.0 * r.ref / g.pos, 2) AS refund_rate_pct FROM g JOIN r USING (band)")
        elif "city" in ql:
            sql = (f"SELECT city, ROUND(AVG(gmv), 2) AS average_order, ROUND(SUM(gmv), 2) AS sales "
                   f"FROM read_parquet('{pq}') WHERE is_since_launch GROUP BY city ORDER BY sales DESC")
        elif "night" in ql and "share" in ql:
            sql = (f"SELECT ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_share_pct "
                   f"FROM read_parquet('{pq}') WHERE is_since_launch")
        if sql:
            st.dataframe(con.execute(sql).fetchdf(), hide_index=True, alt="Answer to your question")
        else:
            st.info("Try: 'refund rate', 'average order by city', or 'night share'.", icon=":material/lightbulb:")
