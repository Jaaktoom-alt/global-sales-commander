import hashlib
from io import BytesIO
from datetime import date

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st

st.set_page_config(page_title="Global Sales Commander", page_icon="📊", layout="wide")

DEFAULT_SOURCE = "https://raw.githubusercontent.com/Jaaktoom-alt/global-sales-commander/main/muugiandmed_capstone.csv"

st.markdown("""
<style>
.block-container {padding-top: 1.5rem; padding-bottom: 2rem;}
[data-testid="stMetric"] {background: rgba(120,120,120,.07); padding: 14px 16px; border-radius: 12px;}
</style>
""", unsafe_allow_html=True)

st.title("🌍 Global Sales Commander")
st.caption("Ülemaailmse müügi ülevaade · andmed uuenevad allika muutumisel")

with st.sidebar:
    st.header("Juhtpaneel")
    source_url = st.text_input("CSV-andmeallika URL", value=DEFAULT_SOURCE)
    refresh_seconds = st.selectbox("Automaatse kontrolli sagedus", [30, 60, 120, 300], index=1)
    if st.button("↻ Värskenda kohe", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

@st.cache_data(ttl=0, show_spinner=False)
def load_data(url: str):
    response = requests.get(url, timeout=20)
    response.raise_for_status()
    raw = response.content
    digest = hashlib.sha256(raw).hexdigest()
    df = pd.read_csv(BytesIO(raw))
    required = ["Kuupäev", "Piirkond", "Tootekategooria", "Müügisumma", "Kasum", "Allahindlus", "Kliendisegment"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError("CSV-st puuduvad veerud: " + ", ".join(missing))
    df["Kuupäev"] = pd.to_datetime(df["Kuupäev"], errors="coerce")
    for col in ["Müügisumma", "Kasum", "Allahindlus"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["Kuupäev", "Müügisumma", "Kasum"])
    return df, digest

try:
    df, digest = load_data(source_url)
except Exception as exc:
    st.error(f"Andmeallika laadimine ebaõnnestus: {exc}")
    st.info("Kontrolli CSV Raw-aadressi ja internetiühendust. Paneel jääb avatuks ning saad allika aadressi parandada.")
    st.stop()

if "last_digest" not in st.session_state:
    st.session_state.last_digest = digest
elif st.session_state.last_digest != digest:
    st.session_state.last_digest = digest
    st.toast("Andmeallikas on muutunud – värsked andmed on laaditud.", icon="🔄")

st.caption(f"Allika kontrollsumma: `{digest[:12]}` · Kirjeid allikas: {len(df):,}")

min_date = df["Kuupäev"].min().date()
max_date = df["Kuupäev"].max().date()

with st.sidebar:
    st.subheader("Filtrid")
    date_range = st.date_input("Kuupäevavahemik", value=(min_date, max_date), min_value=min_date, max_value=max_date)
    regions = st.multiselect("Piirkond", sorted(df["Piirkond"].dropna().unique()), default=sorted(df["Piirkond"].dropna().unique()))
    categories = st.multiselect("Tootekategooria", sorted(df["Tootekategooria"].dropna().unique()), default=sorted(df["Tootekategooria"].dropna().unique()))
    segments = st.multiselect("Kliendisegment", sorted(df["Kliendisegment"].dropna().unique()), default=sorted(df["Kliendisegment"].dropna().unique()))

if isinstance(date_range, tuple) and len(date_range) == 2:
    start_date, end_date = date_range
else:
    start_date = end_date = date_range

filtered = df[
    df["Kuupäev"].dt.date.between(start_date, end_date)
    & df["Piirkond"].isin(regions)
    & df["Tootekategooria"].isin(categories)
    & df["Kliendisegment"].isin(segments)
].copy()

if filtered.empty:
    st.warning("Valitud filtritele vastavaid müügikirjeid ei leitud.")
    st.stop()

sales = filtered["Müügisumma"].sum()
profit = filtered["Kasum"].sum()
margin = (profit / sales * 100) if sales else 0

c1, c2, c3 = st.columns(3)
c1.metric("Müügisumma", f"€{sales:,.2f}")
c2.metric("Kasum", f"€{profit:,.2f}")
c3.metric("Kasumimarginaal", f"{margin:.1f}%")
st.caption(f"Näidatavaid müügikirjeid: **{len(filtered):,}**")

left, right = st.columns(2)
with left:
    by_region = filtered.groupby("Piirkond", as_index=False)["Müügisumma"].sum().sort_values("Müügisumma", ascending=False)
    fig = px.bar(by_region, x="Piirkond", y="Müügisumma", color="Piirkond", title="Müügitulu piirkonniti", text_auto=".2s")
    fig.update_layout(showlegend=False, yaxis_title="Müügisumma (€)", xaxis_title="")
    st.plotly_chart(fig, use_container_width=True)
with right:
    by_category = filtered.groupby("Tootekategooria", as_index=False)["Müügisumma"].sum().sort_values("Müügisumma", ascending=False)
    fig = px.pie(by_category, names="Tootekategooria", values="Müügisumma", hole=.48, title="Müügitulu tootekategooriate järgi")
    st.plotly_chart(fig, use_container_width=True)

trend = filtered.assign(Kuu=filtered["Kuupäev"].dt.to_period("M").dt.to_timestamp()).groupby("Kuu", as_index=False).agg(
    Müügisumma=("Müügisumma", "sum"), Kasum=("Kasum", "sum")
)
fig = px.line(trend, x="Kuu", y=["Müügisumma", "Kasum"], markers=True, title="Müügitulu ja kasum ajas")
fig.update_layout(xaxis_title="", yaxis_title="Eurot (€)", legend_title="")
st.plotly_chart(fig, use_container_width=True)

with st.expander("Vaata filtreeritud andmetabelit"):
    st.dataframe(filtered.sort_values("Kuupäev", ascending=False), use_container_width=True, hide_index=True)
    st.download_button("Laadi filtreeritud CSV alla", filtered.to_csv(index=False).encode("utf-8-sig"), "filtreeritud_myygiandmed.csv", "text/csv")

st.caption("Märkus: automaatne allikakontroll toimub rakenduse uuesti käivitumisel; käsitsi värskendamiseks kasuta külgriba nuppu.")
