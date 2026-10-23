from pathlib import Path
import pandas as pd
import streamlit as st
import folium
# pyrefly: ignore[missing-import]
from streamlit_folium import st_folium

st.set_page_config(page_title="AerisAI", layout="wide")

# CPCB-style PM2.5 categories (ug/m3). Check these against the official table before citing them.
BANDS = [
    (30, "Good", "#2e7d32"),
    (60, "Satisfactory", "#8bc34a"),
    (90, "Moderate", "#fdd835"),
    (120, "Poor", "#fb8c00"),
    (250, "Very poor", "#e53935"),
    (float("inf"), "Severe", "#6a1b1a"),
]

def band(v):
    if pd.isna(v):
        return "No data", "#9e9e9e"
    for upper, name, color in BANDS:
        if v <= upper:
            return name, color

def fmt(v):
    return "n/a" if pd.isna(v) else f"{v:.0f} µg/m³"

@st.cache_data
def load():
    return pd.read_csv(Path(__file__).parent / "data" / "backtest.csv", parse_dates=["time"])

data = load()

st.title("AerisAI: hyperlocal PM2.5 forecast")
st.caption("Backtest on held-out data (1 Aug to 5 Oct 2026). The model never saw these hours in training, "
           "so every forecast can be compared with what actually happened.")

with st.sidebar:
    day = st.date_input("Forecast issued on", value=pd.Timestamp("2026-09-21").date(),
                        min_value=data["time"].min().date(), max_value=data["time"].max().date())
    hour = st.slider("Hour of day (local time)", 0, 23, 12)
    h = st.radio("Forecast horizon", [6, 12, 24], format_func=lambda x: f"{x} hours ahead", horizontal=True)
    show = st.radio("Colour stations by", ["Forecast", "What actually happened"])

issued = pd.Timestamp(day) + pd.Timedelta(hours=hour)
rows = data[data["time"] == issued]
if rows.empty:
    st.warning("No data for that hour. Try another one.")
    st.stop()

pred_col, act_col = f"pred_{h}h", f"actual_{h}h"
color_col = pred_col if show == "Forecast" else act_col
valid_at = issued + pd.Timedelta(hours=h)
st.subheader(f"Issued {issued:%a %d %b %Y, %H:%M}  →  valid {valid_at:%a %d %b, %H:%M}")

m = folium.Map(location=[28.62, 77.33], zoom_start=10, tiles="OpenStreetMap")
for _, r in rows.iterrows():
    _, color = band(r[color_col])
    popup = (f"<b>{r['station']}</b><br>Now: {fmt(r['pm25'])}<br>"
             f"Forecast +{h}h: {fmt(r[pred_col])}<br>Actual +{h}h: {fmt(r[act_col])}")
    folium.CircleMarker(
        location=[r["lat"], r["lon"]], radius=14, color="#222222", weight=1,
        fill=True, fill_color=color, fill_opacity=0.85,
        popup=folium.Popup(popup, max_width=260),
        tooltip=f"{r['station']}: {fmt(r[color_col])}",
    ).add_to(m)
st_folium(m, height=520, width=900, returned_objects=[])

legend = "  ".join(f"<span style='color:{c}; font-size:20px'>●</span> {n}" for _, n, c in BANDS)
st.markdown(legend + "  <span style='color:#9e9e9e; font-size:20px'>●</span> No data", unsafe_allow_html=True)

tbl = rows[["station", "pm25", pred_col, act_col]].copy()
tbl.columns = ["Station", "Now", f"Forecast +{h}h", f"Actual +{h}h"]
tbl["Forecast category"] = tbl[f"Forecast +{h}h"].map(lambda v: band(v)[0])
tbl["Actual category"] = tbl[f"Actual +{h}h"].map(lambda v: band(v)[0])
st.dataframe(tbl.sort_values(f"Forecast +{h}h", ascending=False), hide_index=True)

with st.expander("How much should I trust this?"):
    st.markdown(
        "- This is a **backtest**, not a live service.\n"
        "- Over the test period the model's average error was about 20% lower than the best simple rule "
        "at 6 hours, 17% at 12 hours and 8% at 24 hours. It is least useful at 24 hours.\n"
        "- Forecasts are **smoother than reality** and tend to underestimate sharp spikes.\n"
        "- For Poor-or-worse hours (above 90 µg/m³) the model flags about 37% at 6 hours, 25% at 12 hours "
        "and 19% at 24 hours. Repeating the current value flags about 33%, 32% and 34%. "
        "The model's alerts are right more often (about 55-57% of the time vs 33-38%).\n"
        "- The test period is monsoon and early post-monsoon. Winter was not held out.\n"
        "- Categories apply CPCB-style PM2.5 bands to hourly values; official AQI uses 24-hour averages.\n"
        "- Each circle is one monitoring station. Nothing is estimated between stations.")