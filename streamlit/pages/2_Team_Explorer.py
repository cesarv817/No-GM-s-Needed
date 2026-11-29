import streamlit as st

st.title("Team Explorer")
st.write("Explore individual NFL teams' running back spending, offensive tendencies, and player contracts.")

import os
import pandas as pd
import pymysql

@st.cache_resource
def get_connection():
 return pymysql.connect(
  host=os.environ["DB_HOST"],
  port=int(os.environ["DB_PORT"]),
  user=os.environ["DB_USER"],
  password=os.environ["DB_PASSWORD"],
  database=os.environ["DB_NAME"],
  cursorclass=pymysql.cursors.DictCursor
    )

@st.cache_data(ttl=300)
def load_data():
 conn = get_connection()
 conn.ping(reconnect=True)

 query = """
        SELECT * FROM rb_cap_share
    """

 with conn.cursor() as cursor:
  cursor.execute(query)
  results = cursor.fetchall()

 return pd.DataFrame(results)

data = load_data()
teams = data["team_abbr"].tolist()
selected_team = st.selectbox("Select an NFL Team", teams)

team_data = data[data["team_abbr"] == selected_team]
col1, col2, col3 = st.columns(3)

cap_share = team_data["rb_pct_of_cap"].astype(float).mean()
col1.metric("RB Cap Share", f"{cap_share:.1f}%")

offense_share = team_data["rb_pct_of_offense"].astype(float).mean()
col2.metric("RB Offense Share", f"{offense_share:.1f}%")

pass_pct = team_data["last_season_pass_pct"].astype(float).mean() * 100
col3.metric("Pass % (2025)", f"{pass_pct:.1f}%")

rb_spend = team_data["rb_spend"].astype(float).mean()
st.metric("Total RB Spending (2026)", f"${rb_spend:,.0f}")

st.caption("Spending data is from 2026, while passing play percentages are from 2025.")

st.subheader("Passing Percentage vs. RB Spending")

data["last_season_pass_pct"] = data["last_season_pass_pct"].astype(float) * 100
data["rb_pct_of_cap"] = data["rb_pct_of_cap"].astype(float)

st.scatter_chart(data, x="last_season_pass_pct", y="rb_pct_of_cap", x_label="Passing Plays (%)", y_label="RB Cap Share (%)")
st.caption("Each point represents an NFL team, comparing 2025 passing frequency with 2026 running back salary cap allocation.")

@st.cache_data(ttl=300)
def load_contracts():
 conn = get_connection()
 conn.ping(reconnect=True)

 query = """
  select * FROM rb_contract_value
"""
 with conn.cursor() as cursor:
  cursor.execute(query)
  results = cursor.fetchall()
 return pd.DataFrame(results)

contracts = load_contracts()
team_contracts = contracts[contracts["team_abbr"] == selected_team]

st.subheader("Running Back Roster and Contracts")
st.caption("Comparing running back compensation and player performance.")
st.dataframe(team_contracts[["player_name", "age", "avg_per_year", "fully_guaranteed", "games", "attempts", "yards", "first_downs"]].rename(columns={
 "player_name": "Player",
 "age": "Age",
 "avg_per_year": "Average Annual Salary ($)",
 "fully_guaranteed": "Guaranteed Money ($)",
 "games": "Games",
 "attempts": "Attempts",
 "yards": "Yards",
 "first_downs": "First Downs"
}), hide_index=True)