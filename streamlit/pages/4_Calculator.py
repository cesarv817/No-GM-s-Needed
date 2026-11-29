import os
from decimal import Decimal

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import pymysql
import streamlit as st

st.set_page_config(page_title="Fair Salary Calculator", page_icon="🏈", layout="wide")

#Settings (filled in by docker-compose.yml, defaults match our setup)
DB = dict(
    host=os.getenv("DB_HOST", "db"),
    port=int(os.getenv("DB_PORT", "3306")),
    user=os.getenv("DB_USER", "root"),
    password=os.getenv("DB_PASSWORD", ""),
    database=os.getenv("DB_NAME", "No GM's Needed Project"),
)
MIN_ATTEMPTS = 50  # only fit the formula on backs with real playing time

#Colors: field green, TV first-down yellow, chalk grey, red reference line
TURF, FIRST_DOWN, CHALK, LINE, NAVY = "#2E6B3F", "#E8B100", "#A7B0B8", "#C9473A", "#18263F"


def money(x):
    """12500000 -> $12.5M, 850000 -> $850K"""
    sign = "-" if x < 0 else ""
    x = abs(x)
    return f"{sign}${x / 1e6:.1f}M" if x >= 1e6 else f"{sign}${x / 1e3:.0f}K"


#Database connection
@st.cache_data(ttl=600)  # Streamlit remembers results for 10 minutes so sliders stay fast
def run_query(sql):
    """Run a SQL query against MySQL and return the result as a table."""
    conn = pymysql.connect(**DB, charset="utf8mb4")
    try:
        with conn.cursor() as cur:
            cur.execute(sql)
            df = pd.DataFrame(list(cur.fetchall()), columns=[c[0] for c in cur.description])
    finally:
        conn.close()
    for col in df.columns:  # MySQL sends some numbers as Decimal; convert to normal numbers
        if df[col].map(lambda v: isinstance(v, Decimal)).any():
            df[col] = df[col].astype(float)
    return df


#Formula: salary = intercept + (a x rushing yards) + (b x age), fit by least squares
def fit_model(df):
    d = df[df["attempts"] >= MIN_ATTEMPTS].dropna(subset=["yards", "age", "avg_per_year"])
    X = np.column_stack([np.ones(len(d)), d["yards"], d["age"]]).astype(float)
    y = d["avg_per_year"].to_numpy(float)
    coef, *_ = np.linalg.lstsq(X, y, rcond=None)
    pred = X @ coef
    r2 = 1 - ((y - pred) ** 2).sum() / ((y - y.mean()) ** 2).sum()

    # Honest accuracy check: train on 4/5 of players, test on the other 1/5, repeat 5 times
    idx = np.random.default_rng(1).permutation(len(y))
    scores = []
    for test in np.array_split(idx, 5):
        train_idx = np.setdiff1d(idx, test)
        c, *_ = np.linalg.lstsq(X[train_idx], y[train_idx], rcond=None)
        p = X[test] @ c
        scores.append(1 - ((y[test] - p) ** 2).sum() / ((y[test] - y[test].mean()) ** 2).sum())

    floor = float(y.min())
    return {
        "intercept": coef[0], "per_yard": coef[1], "per_year_of_age": coef[2],
        "r2": r2, "cv_r2": float(np.mean(scores)), "n": len(d), "floor": floor,
        "train": d.assign(predicted=np.maximum(pred, floor)),
    }


def predict(m, yards, age):
    return max(m["intercept"] + m["per_yard"] * yards + m["per_year_of_age"] * age, m["floor"])


def verdict(actual, predicted):
    gap = (actual - predicted) / predicted
    return "Paid above production" if gap > 0.20 else "Bargain" if gap < -0.20 else "Fairly paid"


#Load data
try:
    contracts = run_query("""
        SELECT p.player_name, t.nickname, c.age, c.avg_per_year,
               s.attempts, s.yards, s.first_downs
        FROM contracts c
        JOIN players p ON p.player_id = c.player_id
        JOIN teams   t ON t.team_abbr = c.team_abbr
        LEFT JOIN rb_season_totals s ON s.player_id = c.player_id AND s.season = 2025
    """)
    cap = run_query("SELECT season, total_cap_spend FROM rb_cap_share")
except pymysql.MySQLError as e:
    st.error(f"Couldn't read the database: {e}. Check that the db container is running and "
             "DB_PASSWORD matches SQL_Password in .env, then refresh.")
    st.stop()

m = fit_model(contracts)
avg_team_cap = cap.loc[cap["season"] == cap["season"].max(), "total_cap_spend"].mean()

st.title("Fair Salary Calculator")
st.write("Set a running back's production and age to see what the league's own pay pattern says he's worth.")

#Calculator
left, right = st.columns([1, 1])
with left:
    yards = st.slider("Rushing yards in a season", 0, 2000, 1000, step=25)
    age = st.slider("Age", 21, 33, 26)

fair = predict(m, yards, age)
with right:
    st.metric("Suggested salary per year", money(fair))
    st.metric("Share of an average team's cap", f"{100 * fair / avg_team_cap:.1f}%")
    st.caption(f"Formula: {money(m['intercept'])} + {money(m['per_yard'] * 100)} per 100 yards "
               f"+ {money(m['per_year_of_age'])} per year of age")

#Similar players
st.subheader("Real players with similar seasons")
pool = contracts.dropna(subset=["yards"]).copy()
pool["distance"] = np.hypot((pool["yards"] - yards) / 300, (pool["age"] - age) / 3)
similar = pool.nsmallest(3, "distance")
cols = st.columns(3)
for c, (_, p) in zip(cols, similar.iterrows()):
    c.metric(p["player_name"], money(p["avg_per_year"]))
    c.caption(f"{p['nickname']}, age {int(p['age'])}, {int(p['yards']):,} yards in 2025")

st.divider()

#Tiers of Runners
st.subheader("Baseline pay by role")
st.write("RBs grouped by their 2025 workload. The median is the baseline a team should expect to pay for that role.")

played = contracts[contracts["attempts"] >= MIN_ATTEMPTS].copy()
played["Role"] = pd.cut(played["yards"], [-1, 499, 999, 10_000],
                        labels=["Rotation back (under 500 yds)", "Starter (500 to 999 yds)",
                                "Workhorse (1,000+ yds)"])
tiers = (played.groupby("Role", observed=True)
         .agg(Players=("player_name", "count"),
              median_yards=("yards", "median"),
              median_pay=("avg_per_year", "median"),
              top_pay=("avg_per_year", "max"))
         .reset_index())
tiers["share_of_cap"] = 100 * tiers["median_pay"] / avg_team_cap
st.dataframe(
    tiers, hide_index=True, use_container_width=True,
    column_config={
        "median_yards": st.column_config.NumberColumn("Median yards", format="%d"),
        "median_pay": st.column_config.NumberColumn("Baseline (median) pay", format="$%d"),
        "top_pay": st.column_config.NumberColumn("Highest pay", format="$%d"),
        "share_of_cap": st.column_config.NumberColumn("Baseline as % of cap", format="%.1f%%"),
    },
)

#Check a player
st.subheader("Check a real player")
train = m["train"].copy()
train["Verdict"] = [verdict(a, p) for a, p in zip(train["avg_per_year"], train["predicted"])]
names = sorted(train["player_name"])
pick = st.selectbox("Player", names, index=names.index("Derrick Henry") if "Derrick Henry" in names else 0)
p = train[train["player_name"] == pick].iloc[0]
c1, c2, c3 = st.columns(3)
c1.metric("Actually paid", money(p["avg_per_year"]))
c2.metric("Formula says", money(p["predicted"]))
c3.metric("Verdict", p["Verdict"])

colors = {"Paid above production": LINE, "Bargain": TURF, "Fairly paid": CHALK}
fig = go.Figure()
for v, grp in train.groupby("Verdict"):
    fig.add_scatter(x=grp["predicted"], y=grp["avg_per_year"], mode="markers", name=v,
                    marker=dict(color=colors[v], size=9), text=grp["player_name"],
                    hovertemplate="%{text}<br>Formula $%{x:,.0f} | Paid $%{y:,.0f}<extra></extra>")
fig.add_scatter(x=[p["predicted"]], y=[p["avg_per_year"]], mode="markers", name=pick,
                marker=dict(color=FIRST_DOWN, size=18, line=dict(width=2, color=NAVY)))
lim = [0, max(train["avg_per_year"].max(), train["predicted"].max()) * 1.05]
fig.add_scatter(x=lim, y=lim, mode="lines", line=dict(color=NAVY, dash="dot"),
                name="Paid exactly what the formula says", hoverinfo="skip")
fig.update_layout(height=500, xaxis_title="Formula salary ($)", yaxis_title="Actual salary ($)",
                  xaxis_tickprefix="$", yaxis_tickprefix="$", legend=dict(orientation="h", y=1.1),
                  plot_bgcolor="white")
st.plotly_chart(fig, use_container_width=True)

#How it works
with st.expander("How the formula works"):
    st.write(
        f"We fit a straight line through {m['n']} running backs who have a current contract and had at "
        f"least {MIN_ATTEMPTS} carries in 2025, using their rushing yards and age. "
        f"It explains {m['r2'] * 100:.0f}% of the differences in pay. When tested on players it hadn't seen, "
        f"it explains about {m['cv_r2'] * 100:.0f}%, so treat suggestions as a ballpark, not a contract offer. "
        "Rookie contracts are set by draft position, not production, which is the biggest source of error."
    )

#Data sources
with st.sidebar:
    st.caption("Data: Pro Football Reference (stats), Spotrac / Over The Cap (contracts and cap).")
