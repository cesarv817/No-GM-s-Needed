import streamlit as st

st.title("Are RBs Underpaid?")
st.write("Comparing 2026 NFL running back spending across teams to evaluate how teams financially value the position.")

import os
import pandas as pd
import pymysql

@st.cache_resource
def get_connection():
 return pymysql.connect(host=os.environ["DB_HOST"],

port=int(os.environ["DB_PORT"]),
  user=os.environ["DB_USER"],

password=os.environ["DB_PASSWORD"],
  database=os.environ["DB_NAME"],

cursorclass=pymysql.cursors.DictCursor)

@st.cache_data(ttl=300)
def load_data():
 conn = get_connection()
 conn.ping(reconnect=True)

 query = """
  select * FROM rb_cap_share
"""
 with conn.cursor() as cursor:
  cursor.execute(query)
  results = cursor.fetchall()
 return pd.DataFrame(results)

data = load_data()
data["rb_pct_of_cap"] = data["rb_pct_of_cap"].astype(float)
data["rb_pct_of_offense"] = data["rb_pct_of_offense"].astype(float)
col1, col2, col3 = st.columns(3)

avg_cap = data["rb_pct_of_cap"].mean()
col1.metric("Avg. RB Cap Share", f"{avg_cap:.1f}%")

avg_offense = data["rb_pct_of_offense"].mean()
col2.metric("Avg. RB Offense Share", f"{avg_offense:.1f}%")

avg_rush = (1 - data["last_season_pass_pct"].astype(float).mean()) * 100
col3.metric("Avg. Rush % (2025)", f"{avg_rush:.1f}%")
st.caption("Spending data is from 2026, while rushing play percentages are from 2025. Rushing plays include all positions, not just running backs.")
comparison = st.selectbox("Select Spending Comparison",["Percentage of Cap Spending", "Percentage of Offensive Spending"])

if comparison == "Percentage of Cap Spending":
 st.bar_chart(data, x="team_abbr", y="rb_pct_of_cap")
else:
 st.bar_chart(data, x="team_abbr", y="rb_pct_of_offense")
 

st.subheader("Team Spending Breakdown")
st.write(f"On average, NFL teams allocate {avg_offense:.1f}% of offensive spending to running backs, while rushing plays account for {avg_rush:.1f}% of offensive plays.")
st.caption("This comparison highlights the difference between spending and play selection but does not necessarily prove that running backs are underpaid.")

st.dataframe(data[["team_abbr", "rb_spend", "offense_spend", "total_cap_spend", "rb_pct_of_cap", "rb_pct_of_offense"]].rename(columns={
    "team_abbr": "Team",
    "rb_spend": "RB Spending ($)",
    "offense_spend": "Offensive Spending ($)",
    "total_cap_spend": "Total Cap Spending ($)",
    "rb_pct_of_cap": "RB Cap %",
    "rb_pct_of_offense": "RB Offense %"
}))

