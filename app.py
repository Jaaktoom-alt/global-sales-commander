import hashlib
from datetime import datetime, date
from io import BytesIO

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st

st.set_page_config(page_title="Global Sales Commander", page_icon="🌍", layout="wide")

DEFAULT_SOURCE_URL = (
    "https://raw.githubusercontent.com/Jaaktoom-alt/"
    "global-sales-commander/main/muugiandmed_capstone.csv"
)
REQUIRED_COLUMNS = [
    "Kuupäev", "Piirkond", "Tootekategooria", "Müügisumma",
    "Kasum", "Allahindlus", "Kliendisegment",
]

st.markdown("""
<style>
.block-container {padding-top: 1.4rem; padding-bottom: 2rem;}
[data-testid="stMetric"] {
  background: rgba(120,120,120,.07);
  border: 1px solid rgba(120,120,120,.14);
  padding: 14px 16px; border-radius: 12px;
}
</style>
""", unsafe_allow_html=True)


def parse_csv(raw: bytes) -> pd.DataFrame:
    data = pd.read_csv(BytesIO(raw), encoding="utf-8-sig")
    missing = [c for c in REQUIRED_COLUMNS if c not in data.columns]
    if missing:
        raise ValueError("CSV-failist puuduvad nõutud veerud: " + ", ".join(missing))
    data = data[REQUIRED_COLUMNS].copy()
    data["Kuupäev"] = pd.to_datetime(data["Kuupäev"], errors="coerce")
    for col in ["Müügisumma", "Kasum", "Allahindlus"]:
        data[col] = pd.to_numeric(data[col], errors="coerce")
    if data["Kuupäev"].isna().any():
        raise ValueError("Kuupäeva veerus leidub vigaseid või puuduvaid väärtusi.")
    if data[["Müügisumma", "Kasum", "Allahindlus"]].isna().any().any():
        raise ValueError("Arvulistes veergudes leidub vigaseid või puuduvaid väärtusi.")
    return data


def fetch_source(url: str):
    response = requests.get(url, timeout=25, headers={"Cache-Control": "no-cache"})
    response.raise_for_status()
    raw = response.content
    digest = hashlib.sha256(raw).hexdigest()
    data = parse_csv(raw)
    return data, digest


def money(value):
    # Andmestikus pole valuutat määratud; kasuta neutraalset nimetust.
    return f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", " ")


if "source_url" not in st.session_state:
    st.session_state.source_url = DEFAULT_SOURCE_URL
if "data_snapshot" not in st.session_state:
    st.session_state.data_snapshot = None
if "source_hash" not in st.session_state:
    st.session_state.source_hash = None
if "last_success" not in st.session_state:
    st.session_state.last_success = None
if "source_error" not in st.session_state:
    st.session_state.source_error = None
if "last_row_count" not in st.session_state:
    st.session_state.last_row_count = 0

# Andmeallika kontroll toimub aktiivse seansi ajal iga 15 sekundi järel.
@st.fragment(run_every="15s")
def automatic_source_check():
    try:
        fresh_data, fresh_hash = fetch_source(st.session_state.source_url)
        if fresh_hash != st.session_state.source_hash:
            st.session_state.data_snapshot = fresh_data
            st.session_state.source_hash = fresh_hash
            st.session_state.last_success = datetime.now().astimezone()
            st.session_state.last_row_count = len(fresh_data)
            st.session_state.source_error = None
            st.rerun()
    except Exception as exc:
        st.session_state.source_error = str(exc)
    if st.session_state.source_error:
        st.error(
            "Andmeallika kontroll ebaõnnestus. Kuvatud andmeid ei tohi pidada "
            "värsketeks. Viga: " + st.session_state.source_error
        )
    else:
        st.caption("Automaatne andmeallika kontroll: iga 15 sekundi järel (aktiivse seansi ajal).")


st.title("🌍 Global Sales Commander")
st.caption("Müügitulemuste ülevaade · filtreeritavad KPI-d ja interaktiivsed graafikud")

with st.sidebar:
    st.header("Juhtpaneel")
    st.text_input("CSV-andmeallika Raw-URL", key="source_url")
    if st.button("↻ Värskenda kohe", use_container_width=True):
        try:
            fresh_data, fresh_hash = fetch_source(st.session_state.source_url)
            st.session_state.data_snapshot = fresh_data
            st.session_state.source_hash = fresh_hash
            st.session_state.last_success = datetime.now().astimezone()
            st.session_state.last_row_count = len(fresh_data)
            st.session_state.source_error = None
            st.rerun()
        except Exception as exc:
            st.session_state.source_error = str(exc)
            st.error(f"Andmeallika laadimine ebaõnnestus: {exc}")
    if st.button("Lähtesta filtrid", use_container_width=True):
        for key in ["region_filter", "category_filter", "segment_filter", "date_filter", "all_period"]:
            st.session_state.pop(key, None)
        st.rerun()

# Esmane laadimine: ilma kohaliku varukoopia vaikse kasutamiseta.
if st.session_state.data_snapshot is None:
    try:
        initial_data, initial_hash = fetch_source(st.session_state.source_url)
        st.session_state.data_snapshot = initial_data
        st.session_state.source_hash = initial_hash
        st.session_state.last_success = datetime.now().astimezone()
        st.session_state.last_row_count = len(initial_data)
    except Exception as exc:
        st.error(f"Andmeallika laadimine ebaõnnestus: {exc}")
        st.info("Kontrolli Raw-URL-i, GitHubi hoidla nähtavust ja CSV-faili veerge.")
        st.stop()

automatic_source_check()
df = st.session_state.data_snapshot.copy()

min_date = df["Kuupäev"].min().date()
max_date = df["Kuupäev"].max().date()
regions_all = sorted(df["Piirkond"].dropna().unique().tolist())
categories_all = sorted(df["Tootekategooria"].dropna().unique().tolist())
segments_all = sorted(df["Kliendisegment"].dropna().unique().tolist())

with st.sidebar:
    st.subheader("Filtrid")
    all_period = st.checkbox("Kogu periood (ka hiljem lisanduvad kuupäevad)", value=True, key="all_period")
    if all_period:
        selected_dates = (min_date, max_date)
        st.caption(f"Kogu periood: {min_date:%d.%m.%Y} – {max_date:%d.%m.%Y}")
    else:
        selected_dates = st.date_input(
            "Kuupäevavahemik",
            value=(min_date, max_date),
            min_value=min_date,
            max_value=max_date,
            key="date_filter",
        )
    regions = st.multiselect("Piirkond", regions_all, default=regions_all, key="region_filter")
    categories = st.multiselect("Tootekategooria", categories_all, default=categories_all, key="category_filter")
    segments = st.multiselect("Kliendisegment", segments_all, default=segments_all, key="segment_filter")

if isinstance(selected_dates, (tuple, list)) and len(selected_dates) == 2:
    start_date, end_date = selected_dates
else:
    start_date = end_date = None

if start_date is None or end_date is None:
    st.warning("Vali täielik algus- ja lõppkuupäev.")
    st.stop()
if start_date > end_date:
    st.warning("Alguskuupäev ei saa olla lõppkuupäevast hilisem.")
    st.stop()

mask = (
    df["Kuupäev"].dt.date.between(start_date, end_date)
    & df["Piirkond"].isin(regions)
    & df["Tootekategooria"].isin(categories)
    & df["Kliendisegment"].isin(segments)
)
filtered = df.loc[mask].copy()

last_success = st.session_state.last_success
if last_success:
    st.caption(
        f"Andmeallika SHA-256: `{st.session_state.source_hash[:12]}` · "
        f"Kirjeid allikas: {st.session_state.last_row_count} · "
        f"Viimane edukas päring: {last_success.strftime('%d.%m.%Y %H:%M:%S %Z')}"
    )

st.subheader("Põhinäitajad")
sales_total = filtered["Müügisumma"].sum() if not filtered.empty else 0.0
profit_total = filtered["Kasum"].sum() if not filtered.empty else 0.0
margin = (100 * profit_total / sales_total) if sales_total != 0 else None

k1, k2, k3 = st.columns(3)
k1.metric("Müügisumma kokku", money(sales_total) + " rahaühikut")
k2.metric("Kasum kokku", money(profit_total) + " rahaühikut")
k3.metric("Kasumimarginaal", f"{margin:.2f}%" if margin is not None else "Ei saa arvutada")
st.caption(f"Näidatavaid müügikirjeid: **{len(filtered)}**")

if filtered.empty:
    st.warning("Valitud filtritele vastavaid müügikirjeid ei leitud. Summad on 0 ja kasumimarginaali ei saa arvutada.")
else:
    st.subheader("Müügianalüüsi automaatsed järeldused")
    c1, c2, c3 = st.columns(3)

    region_summary = filtered.groupby("Piirkond", as_index=False).agg(
        Muugisumma=("Müügisumma", "sum"), Kasum=("Kasum", "sum")
    ).sort_values("Muugisumma", ascending=False)
    category_summary = filtered.groupby("Tootekategooria", as_index=False).agg(
        Muugisumma=("Müügisumma", "sum"), Kasum=("Kasum", "sum")
    ).sort_values("Kasum", ascending=False)
    segment_summary = filtered.groupby("Kliendisegment", as_index=False).agg(
        Muugisumma=("Müügisumma", "sum"), Kasum=("Kasum", "sum")
    )
    segment_summary["Marginaal"] = segment_summary.apply(
        lambda r: 100 * r["Kasum"] / r["Muugisumma"] if r["Muugisumma"] != 0 else float("nan"),
        axis=1,
    )
    segment_summary = segment_summary.dropna(subset=["Marginaal"]).sort_values("Marginaal")

    with c1:
        if not region_summary.empty:
            r = region_summary.iloc[0]
            st.markdown("**Suurima müügituluga piirkond**")
            st.markdown(f"### {r['Piirkond']}")
            st.write(f"Müügitulu: {money(r['Muugisumma'])} rahaühikut")
            st.write(f"Kasum: {money(r['Kasum'])} rahaühikut")
    with c2:
        if not category_summary.empty:
            r = category_summary.iloc[0]
            st.markdown("**Suurima kogukasumiga kategooria**")
            st.markdown(f"### {r['Tootekategooria']}")
            st.write(f"Kasum: {money(r['Kasum'])} rahaühikut")
            st.write(f"Müügitulu: {money(r['Muugisumma'])} rahaühikut")
    with c3:
        if not segment_summary.empty:
            r = segment_summary.iloc[0]
            st.markdown("**Madalaima kasumimarginaaliga segment**")
            st.markdown(f"### {r['Kliendisegment']}")
            st.write(f"Marginaal: {r['Marginaal']:.2f}%")
            st.write(f"Kasum: {money(r['Kasum'])} rahaühikut")
    st.caption("Suur müügitulu ei tähenda automaatselt suuremat kasumlikkust. Madal marginaal vajab täiendavat uurimist.")

    st.subheader("Interaktiivsed graafikud")
    # 1. Müügisumma ajas, kuude kaupa.
    trend = (
        filtered.assign(Kuu=filtered["Kuupäev"].dt.to_period("M").dt.to_timestamp())
        .groupby("Kuu", as_index=False)["Müügisumma"].sum()
        .sort_values("Kuu")
    )
    fig_line = px.line(
        trend, x="Kuu", y="Müügisumma", markers=True,
        title="Müügisumma ajas (kuude kaupa)",
        labels={"Kuu": "Kuu", "Müügisumma": "Müügisumma (rahaühikut)"},
    )
    fig_line.update_layout(hovermode="x unified")
    st.plotly_chart(fig_line, use_container_width=True)

    # 2. Iga müügikirje eraldi punktina; kahjumlikud kirjed jäävad alles.
    scatter = filtered.copy()
    scatter["Allahindlus (%)"] = scatter["Allahindlus"] * 100
    fig_scatter = px.scatter(
        scatter, x="Müügisumma", y="Kasum", color="Tootekategooria",
        hover_data={
            "Piirkond": True, "Kliendisegment": True,
            "Allahindlus (%)": ":.1f", "Kuupäev": True,
            "Müügisumma": ":.2f", "Kasum": ":.2f",
        },
        title="Müügisumma ja kasumi seos müügikirjete kaupa",
        labels={
            "Müügisumma": "Müügisumma (rahaühikut)",
            "Kasum": "Kasum (rahaühikut)",
            "Tootekategooria": "Tootekategooria",
        },
    )
    fig_scatter.add_hline(y=0, line_dash="dash", line_color="red", annotation_text="Kasumi nulljoon")
    st.plotly_chart(fig_scatter, use_container_width=True)

    # 3. Müügisumma tootekategooriate kaupa.
    category_sales = (
        filtered.groupby("Tootekategooria", as_index=False)["Müügisumma"]
        .sum().sort_values("Müügisumma", ascending=False)
    )
    fig_bar = px.bar(
        category_sales, x="Tootekategooria", y="Müügisumma",
        title="Müügisumma tootekategooriate kaupa",
        labels={
            "Tootekategooria": "Tootekategooria",
            "Müügisumma": "Müügisumma (rahaühikut)",
        },
        text_auto=",.2f",
    )
    st.plotly_chart(fig_bar, use_container_width=True)

with st.expander("Vaata filtreeritud andmetabelit"):
    st.dataframe(filtered.sort_values("Kuupäev", ascending=False), use_container_width=True, hide_index=True)
    st.download_button(
        "Laadi filtreeritud CSV alla",
        filtered.to_csv(index=False).encode("utf-8-sig"),
        "filtreeritud_myygiandmed.csv",
        "text/csv",
    )

st.caption(
    "Andmeid kontrollitakse iga 15 sekundi järel aktiivse brauseriseansi ajal. "
    "Automaatne kontroll ei ole taustateenus pärast lehe sulgemist."
)
