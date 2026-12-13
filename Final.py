# Run with: streamlit run final.py
"""
Name:
CS230: Section 5
Data: Global Power Plant Database (6 countries)
URL:
Description:
LLM(s) used: Claude
References:
"""

import csv
import os
import pandas as pd
import streamlit as st
import pydeck as pdk

DATA_FILE = "power_plants_6_countries.csv"
WATCHLIST_FILE = "watchlist.csv"

# ---------- Load the data ----------
try:
    df = pd.read_csv(DATA_FILE)
except FileNotFoundError:
    st.error("Could not find the data file. Put " + DATA_FILE + " in the same folder as this app.")
    st.stop()

# ---------- Clean the data ----------
# Keep only the columns this app uses
df = df[["country_long", "name", "capacity_mw", "latitude", "longitude", "primary_fuel", "owner"]]

# Remove plants with a capacity of 0 (nothing to analyze)
df = df[df["capacity_mw"] > 0]

# Keep only the renewable plants
renewable_fuels = ["Solar", "Wind", "Hydro", "Biomass", "Geothermal", "Wave and Tidal"]
renewables = df[df["primary_fuel"].isin(renewable_fuels)]


# ---------- Chart function (used by Q1, Q2 and Q3) ----------
def show_bar_chart(data, title, category_label, value_label, horizontal=False, color="#2e8b57"):
    # Sort largest first
    data = data.sort_values(ascending=False)

    # Put "1.", "2.", ... in front of each name so the chart keeps the order
    # (otherwise Streamlit sorts the bars alphabetically)
    new_names = []
    rank = 1
    for name in data.index:
        new_names.append(str(rank) + ". " + name)
        rank = rank + 1
    data.index = new_names

    st.subheader(title)
    # Streamlit always puts x_label on the names side, even when the bars are horizontal
    st.bar_chart(data, horizontal=horizontal, x_label=category_label, y_label=value_label, color=color)


# ---------- Country summary function ----------
def summarize_countries(plants):
    return {c: {"Plants": len(g), "Total capacity (GW)": round(g["capacity_mw"].sum() / 1000, 1),
                "Average plant size (MW)": round(g["capacity_mw"].mean(), 1)}
            for c, g in plants.groupby("country_long")}


# ---------- Watchlist functions ----------
def save_to_watchlist(owner, country, fuel, capacity):
    # Check before opening, because opening in "a" mode creates the file
    is_new_file = not os.path.exists(WATCHLIST_FILE)

    # "a" = append: add to the end of the file without erasing what's already there
    with open(WATCHLIST_FILE, "a", newline="") as file:
        writer = csv.writer(file)
        if is_new_file:
            writer.writerow(["owner", "country", "fuel", "capacity_mw"])
        writer.writerow([owner, country, fuel, round(capacity, 1)])


def load_watchlist():
    # If nothing has been saved yet, there is no file to read
    if not os.path.exists(WATCHLIST_FILE):
        return None
    return pd.read_csv(WATCHLIST_FILE)


# ---------- Page title ----------
st.title("Renewable Energy Investment Explorer")
st.write("Explore renewable power plants in six countries.")

# ---------- Question 1 ----------
st.header("Q1: Which countries have the most renewable energy plants?")

countries = sorted(df["country_long"].unique())
chosen = st.multiselect("Choose countries", countries, default=countries)

# Q2 and Q3 also need at least one country, so stop the page here if none are picked
if len(chosen) == 0:
    st.warning("Pick at least one country to see results.")
    st.stop()

# Keep only plants in the chosen countries
q1 = renewables[renewables["country_long"].isin(chosen)]

# Count the plants in each country
counts = q1["country_long"].value_counts()
show_bar_chart(counts, "Renewable Plants by Country", "Country", "Number of plants")
st.caption("Plant count rewards countries with many small plants, so compare it with "
           "total capacity below before drawing conclusions.")

# Summary table: plants, total capacity and average plant size per country
summary = summarize_countries(q1)
st.dataframe(pd.DataFrame.from_dict(summary, orient="index"))

# Map: one green dot per plant
layer = pdk.Layer(
    "ScatterplotLayer",
    data=q1,
    get_position=["longitude", "latitude"],
    get_radius=3000,
    radius_min_pixels=4,
    get_fill_color=[34, 139, 34],
    pickable=True,
    auto_highlight=True,
)
view = pdk.ViewState(latitude=30, longitude=0, zoom=1)
tooltip = {"text": "{name}\n{primary_fuel}, {capacity_mw} MW"}
st.pydeck_chart(pdk.Deck(layers=[layer], initial_view_state=view, tooltip=tooltip))

# ---------- Question 2 ----------
st.header("Q2: What percentage of a renewable source's capacity is in each country?")

fuel = st.selectbox("Choose a renewable source", renewable_fuels)

# Plants of the chosen fuel in the chosen countries
q2 = q1[q1["primary_fuel"] == fuel]

if len(q2) == 0:
    st.info("None of the selected countries have " + fuel + " plants. Try another source or add countries.")
else:
    # Add up the capacity (MW) of that fuel in each country
    capacity_by_country = q2.groupby("country_long")["capacity_mw"].sum()

    # Turn each country's capacity into a percentage of the total
    share = capacity_by_country / capacity_by_country.sum() * 100

    show_bar_chart(share, "Share of " + fuel + " Capacity by Country", "Country",
                   "Share of capacity (%)", color="#3cb371")
    st.caption("Percentages are based on total capacity (MW), the most a plant can produce, "
               "not on how much electricity it actually produced.")

# ---------- Question 3 ----------
st.header("Q3: Who is my competition in a specific country?")

# Start on the United Kingdom if it's chosen (it has the most owner data)
start = 0
if "United Kingdom" in chosen:
    start = chosen.index("United Kingdom")
country = st.selectbox("Choose one country", chosen, index=start)

# Plants of the chosen fuel in that one country
q3 = q1[(q1["country_long"] == country) & (q1["primary_fuel"] == fuel)]

# Only the plants that list an owner
with_owner = q3.dropna(subset=["owner"])

if len(q3) == 0:
    st.info(country + " has no " + fuel + " plants in this dataset. Try a different country or source.")
elif len(with_owner) == 0:
    st.info("No owner information is listed for " + fuel + " plants in " + country + ". "
            "Try a different country or source.")
else:
    # Total capacity per owner, biggest first, keep the top 5
    owner_totals = with_owner.groupby("owner")["capacity_mw"].sum()
    owner_totals = owner_totals.sort_values(ascending=False)
    top_owners = owner_totals.head(5)

    show_bar_chart(top_owners, "Top " + fuel + " Owners in " + country, "Owner",
                   "Total capacity (MW)", horizontal=True)

    # Warn the user how much of the data is missing an owner
    percent_listed = round(len(with_owner) / len(q3) * 100)
    st.caption(str(percent_listed) + "% of " + fuel + " plants in " + country + " list an owner. "
               "Plants with no owner listed are left out of this chart.")

    # Let the investor save a competitor to keep an eye on
    pick = st.selectbox("Save a competitor to your watchlist", top_owners.index)
    if st.button("Add to watchlist"):
        save_to_watchlist(pick, country, fuel, top_owners[pick])
        st.success("Saved " + pick + " to your watchlist.")

# ---------- Watchlist ----------
st.header("My Watchlist")

if st.button("Clear watchlist"):
    if os.path.exists(WATCHLIST_FILE):
        os.remove(WATCHLIST_FILE)

watchlist = load_watchlist()
if watchlist is None:
    st.info("Your watchlist is empty. Save a competitor in Q3 to add one.")
else:
    st.dataframe(watchlist, hide_index=True)
