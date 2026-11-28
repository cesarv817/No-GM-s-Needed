
import os
import streamlit as st
import pandas as pd
import pymysql

st.title("No GM's Needed")

st.header("NFL Running Back Salary and Performance Analysis")

st.write("Analyzing NFL running back performance from 2020-2025.")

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
        SELECT
            player_name,
            season,
            teams,
            games,
            attempts,
            yards,
            yards_per_carry
        FROM rb_season_totals
        WHERE season BETWEEN 2020 AND 2025
        ORDER BY player_name ASC, season DESC
    """


    with conn.cursor() as cursor:
        cursor.execute(query)
        results = cursor.fetchall()

    return pd.DataFrame(results)

st.subheader("Running Back Statistics")

try:
    data = load_data()
    st.dataframe(data, width="stretch")

except Exception as e:
    st.error("Unable to load running back data.")
    st.exception(e)
