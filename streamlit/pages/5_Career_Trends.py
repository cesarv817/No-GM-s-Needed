import os
from decimal import Decimal

import pandas as pd
import plotly.graph_objects as go
import pymysql
import streamlit as st

st.set_page_config(page_title="Career Trends", page_icon="🏈", layout="wide")

#Settings 
DB = dict(
    host=os.getenv("DB_HOST", "db"),
    port=int(os.getenv("DB_PORT", "3306")),
    user=os.getenv("DB_USER", "root"),
    password=os.getenv("DB_PASSWORD", ""),
    database=os.getenv("DB_NAME", "No GM's Needed Project"),
)

#Colors: field green, TV first-down yellow, chalk grey, red reference line
TURF, FIRST_DOWN, CHALK, LINE, NAVY = "#2E6B3F", "#E8B100", "#A7B0B8", "#C9473A", "#18263F"


#Database connection
@st.cache_data(ttl=600)  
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


#Load data
try:
    seasons = run_query("SELECT * FROM rb_season_totals")
except pymysql.MySQLError as e:
    st.error(f"Couldn't read the database: {e}. Check that the db container is running and "
             "DB_PASSWORD matches SQL_Password in .env, then refresh.")
    st.stop()
seasons["season"] = seasons["season"].astype(int)

st.title("Career Trends")
st.write("Follow running backs across the 2020 to 2025 seasons and see when production peaks.")

METRICS = {
    "Rushing yards": "yards",
    "Yards per carry": "yards_per_carry",
    "Yards per game": "yards_per_game",
    "First downs": "first_downs",
    "Broken tackles": "broken_tackles",
}

#Compare players
st.subheader("Compare players season by season")
seasons_played = seasons.groupby("player_name")["season"].nunique()
choices = sorted(seasons_played[seasons_played >= 2].index)  # need 2+ seasons to draw a line
defaults = [p for p in ["Derrick Henry", "Saquon Barkley", "Christian McCaffrey"] if p in choices]
players = st.multiselect("Players (up to 5)", choices, default=defaults, max_selections=5)
metric_label = st.radio("Measure", list(METRICS), horizontal=True)
metric = METRICS[metric_label]

if players:
    fig = go.Figure()
    for p in players:
        d = seasons[seasons["player_name"] == p].sort_values("season")
        fig.add_scatter(x=d["season"], y=d[metric], mode="lines+markers", name=p,
                        customdata=d["age"],
                        hovertemplate=f"{p}<br>%{{x}}: %{{y:,.1f}} (age %{{customdata}})<extra></extra>")
    fig.update_layout(height=440, xaxis=dict(dtick=1, title="Season"), yaxis_title=metric_label,
                      legend=dict(orientation="h", y=1.1), plot_bgcolor="white",
                      colorway=[TURF, FIRST_DOWN, LINE, "#4C6A92", "#8C6D46"])
    st.plotly_chart(fig, use_container_width=True)
else:
    st.write("Pick at least one player to draw his career.")

st.divider()

#Age curve
st.subheader("When do running backs peak?")
min_att = st.slider("Only count seasons with at least this many carries", 25, 200, 100, step=25)
curve = (seasons[seasons["attempts"] >= min_att]
         .groupby("age")
         .agg(avg=("yards_per_game", "mean"), seasons=("player_name", "count"))
         .reset_index())
curve = curve[curve["seasons"] >= 5]  # skip ages with too few players to trust

if curve.empty:
    st.write("No ages have enough seasons at this level. Lower the carries filter.")
else:
    peak = curve.loc[curve["avg"].idxmax()]
    fig2 = go.Figure(go.Bar(
        x=curve["age"], y=curve["avg"], customdata=curve["seasons"],
        marker_color=[FIRST_DOWN if a == peak["age"] else CHALK for a in curve["age"]],
        hovertemplate="Age %{x}: %{y:.1f} yards per game (%{customdata} seasons)<extra></extra>",
    ))
    fig2.update_layout(height=400, xaxis=dict(dtick=1, title="Age"),
                       yaxis_title="Average yards per game", plot_bgcolor="white")
    st.plotly_chart(fig2, use_container_width=True)
    st.info(
        f"Running backs averaged the most yards per game at age {int(peak['age'])} "
        f"({peak['avg']:.1f} per game, 2020 to 2025), and few backs keep that level for long after. "
        "A second contract usually starts around 26 or 27, so most of a multi-year deal covers the years "
        "after a back's peak. That's one reason teams keep RB pay low."
    )

#Data sources
with st.sidebar:
    st.caption("Data: Pro Football Reference (rushing stats, 2020 to 2025).")
