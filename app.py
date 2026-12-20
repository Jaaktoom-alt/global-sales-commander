import hashlib
from datetime import datetime
from io import BytesIO

import pandas as pd
import plotly.express as px
import requests
import streamlit as st
from streamlit_autorefresh import st_autorefresh

st.set_page_config(
    page_title="Global Sales Commander",
    page_icon="🌍",
    layout="wide",
)

DEFAULT_SOURCE = (
    "https://raw.githubusercontent.com/Jaaktoom-alt/"
    "global-sales-commander/main/muugiandmed_capstone.csv"
)

st.markdown(
    """
    <style>
    .block-container {padding-top: 1.5rem; padding-bottom: 2rem;}
    [data-testid="stMetric"] {
        background: rgba(120,120,120,.07);
        padding: 14px 16px;
        border-radius: 12px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("🌍 Global Sales Commander")
st.caption("Ülemaailmse müügi ülevaade · andmeid kontrollitakse automaatselt")

with st.sidebar:
    st.header("Juhtpaneel")
    source_url = st.text_input("CSV-andmeallika URL", value=DEFAULT_SOURCE)
    refresh_seconds = st.selectbox(
        "Automaatse kontrolli sagedus (sekundites)",
        [30, 60, 120, 300],
        index=1,
    )
    st_autorefresh(
        interval=refresh_seconds * 1000,
        key="sales_data_auto_refresh",
    )
    if st.button("↻ Värskenda kohe", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

@st.cache_data(ttl=0, show_spinner=False)
def load_data(url: str):
    response = requests.get(url, timeout=30)
    response.raise_for_status()
    raw = response.content
    digest = hashlib.sha256(raw).hexdigest()
    data = pd.read_csv(BytesIO(raw))

    required = [
        "Kuupäev",
        "Piirkond",
        "Tootekategooria",
        "Müügisumma",
        "Kasum",
        "Allahindlus",
        "Kliendisegment",
    ]
    missing = [column for column in required if column not in data.columns]
    if missing:
        raise ValueError("CSV-failist puuduvad veerud: " + ", ".join(missing))

    data["Kuupäev"] = pd.to_datetime(data["Kuupäev"], errors="coerce")
    for column in ["Müügisumma", "Kasum", "Allahindlus"]:
        data[column] = pd.to_numeric(data[column], errors="coerce")

    data = data.dropna(subset=["Kuupäev", "Müügisumma", "Kasum"]).copy()
    return data, digest

try:
    with st.spinner("Laadin müügiandmeid…"):
        df, digest = load_data(source_url)
except Exception as error:
    st.error(f"Andmeallika laadimine ebaõnnestus: {error}")
    st.info(
        "Kontrolli, kas CSV Raw-aadress on õige ja fail on GitHubi "
        "hoidla main-harus olemas."
    )
    st.stop()

now = datetime.now().astimezone()
st.caption(
    f"Andmeallika kontrollsumma: `{digest[:12]}` · "
    f"Kirjeid allikas: {len(df):,} · "
    f"Viimane kontroll: {now.strftime('%d.%m.%Y %H:%M:%S %Z')}"
)

min_date = df["Kuupäev"].min().date()
max_date = df["Kuupäev"].max().date()

with st.sidebar:
    st.subheader("Filtrid")
    date_range = st.date_input(
        "Kuupäevavahemik",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
    )
    regions_all = sorted(df["Piirkond"].dropna().unique().tolist())
    categories_all = sorted(df["Tootekategooria"].dropna().unique().tolist())
    segments_all = sorted(df["Kliendisegment"].dropna().unique().tolist())

    regions = st.multiselect("Piirkond", regions_all, default=regions_all)
    categories = st.multiselect(
        "Tootekategooria", categories_all, default=categories_all
    )
    segments = st.multiselect(
        "Kliendisegment", segments_all, default=segments_all
    )

if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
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
margin = profit / sales * 100 if sales else 0

col1, col2, col3 = st.columns(3)
col1.metric("Müügisumma", f"€{sales:,.2f}")
col2.metric("Kasum", f"€{profit:,.2f}")
col3.metric("Kasumimarginaal", f"{margin:.1f}%")
st.caption(f"Näidatavaid müügikirjeid: **{len(filtered):,}**")

left, right = st.columns(2)

with left:
    by_region = (
        filtered.groupby("Piirkond", as_index=False)["Müügisumma"]
        .sum()
        .sort_values("Müügisumma", ascending=False)
    )
    fig_region = px.bar(
        by_region,
        x="Piirkond",
        y="Müügisumma",
        color="Piirkond",
        title="Müügitulu piirkonniti",
        text_auto=",.0f",
    )
    fig_region.update_layout(
        showlegend=False,
        yaxis_title="Müügitulu (€)",
        xaxis_title="",
    )
    st.plotly_chart(fig_region, use_container_width=True)

with right:
    by_category = (
        filtered.groupby("Tootekategooria", as_index=False)["Müügisumma"]
        .sum()
        .sort_values("Müügisumma", ascending=False)
    )
    fig_category = px.pie(
        by_category,
        names="Tootekategooria",
        values="Müügisumma",
        hole=0.48,
        title="Müügitulu tootekategooriate järgi",
    )
    st.plotly_chart(fig_category, use_container_width=True)

trend = (
    filtered.assign(Kuu=filtered["Kuupäev"].dt.to_period("M").dt.to_timestamp())
    .groupby("Kuu", as_index=False)
    .agg(Müügisumma=("Müügisumma", "sum"), Kasum=("Kasum", "sum"))
)
fig_trend = px.line(
    trend,
    x="Kuu",
    y=["Müügisumma", "Kasum"],
    markers=True,
    title="Müügitulu ja kasum ajas",
)
fig_trend.update_layout(
    xaxis_title="",
    yaxis_title="Eurot (€)",
    legend_title="",
)
st.plotly_chart(fig_trend, use_container_width=True)


st.subheader("🔎 Müügianalüüsi automaatsed järeldused")
st.caption("Järeldused arvutatakse uuesti vastavalt valitud kuupäevadele ja filtritele.")

region_summary = (
    filtered.groupby("Piirkond", as_index=False)
    .agg(Müügitulu=("Müügisumma", "sum"), Kasum=("Kasum", "sum"))
)
region_summary["Marginaal_pct"] = (
    region_summary["Kasum"] / region_summary["Müügitulu"].replace(0, pd.NA) * 100
)
category_summary = (
    filtered.groupby("Tootekategooria", as_index=False)
    .agg(Müügitulu=("Müügisumma", "sum"), Kasum=("Kasum", "sum"))
)
category_summary["Marginaal_pct"] = (
    category_summary["Kasum"] / category_summary["Müügitulu"].replace(0, pd.NA) * 100
)
segment_summary = (
    filtered.groupby("Kliendisegment", as_index=False)
    .agg(Müügitulu=("Müügisumma", "sum"), Kasum=("Kasum", "sum"))
)
segment_summary["Marginaal_pct"] = (
    segment_summary["Kasum"] / segment_summary["Müügitulu"].replace(0, pd.NA) * 100
)

insight_cols = st.columns(3)

if not region_summary.empty:
    top_region = region_summary.loc[region_summary["Müügisumma"].idxmax()]
    with insight_cols[0]:
        st.markdown("**🏆 Suurima müügituluga piirkond**")
        st.markdown(f"### {top_region['Piirkond']}")
        st.write(f"Müügitulu: **€{top_region['Müügitulu']:,.2f}**")
        st.write(f"Kasum: €{top_region['Kasum']:,.2f}")

if not category_summary.empty:
    top_category = category_summary.loc[category_summary["Kasum"].idxmax()]
    with insight_cols[1]:
        st.markdown("**💰 Suurima kogukasumiga kategooria**")
        st.markdown(f"### {top_category['Tootekategooria']}")
        st.write(f"Kasum: **€{top_category['Kasum']:,.2f}**")
        st.write(f"Müügitulu: €{top_category['Müügitulu']:,.2f}")

valid_segments = segment_summary.dropna(subset=["Marginaal_pct"])
if not valid_segments.empty:
    weakest_segment = valid_segments.loc[valid_segments["Marginaal_pct"].idxmin()]
    with insight_cols[2]:
        st.markdown("**⚠️ Madalaima kasumimarginaaliga segment**")
        st.markdown(f"### {weakest_segment['Kliendisegment']}")
        st.write(f"Marginaal: **{weakest_segment['Marginaal_pct']:.1f}%**")
        st.write(f"Kasum: €{weakest_segment['Kasum']:,.2f}")

st.caption(
    "Tõlgendus: suurim müügitulu ei tähenda automaatselt suurimat kasumlikkust. "
    "Madalaima marginaaliga segment vajab täiendavat uurimist; üksnes see näitaja "
    "ei tõesta, miks tulemus on nõrgem."
)

with st.expander("Vaata filtreeritud andmetabelit"):
    st.dataframe(
        filtered.sort_values("Kuupäev", ascending=False),
        use_container_width=True,
        hide_index=True,
    )
    st.download_button(
        "Laadi filtreeritud CSV alla",
        filtered.to_csv(index=False).encode("utf-8-sig"),
        "filtreeritud_myygiandmed.csv",
        "text/csv",
    )

st.caption(
    f"Automaatne andmeallika kontroll toimub iga {refresh_seconds} sekundi järel. "
    "Kontroll käivitub ajal, mil rakenduse vaade on avatud."
)


st.caption(
    f"Automaatne andmeallika kontroll toimub iga {refresh_seconds} sekundi järel. "
    "Kontroll käivitub ajal, mil rakenduse vaade on avatud."
)
