"""
Eredivisie Analytics — Streamlit app.

Run with:
    streamlit run app.py
"""

import streamlit as st
import pandas as pd

import data_layer as dl

st.set_page_config(page_title="Eredivisie Analytics", page_icon="⚽", layout="wide")

# ── Load data ─────────────────────────────────────────────────────────────────

@st.cache_data
def load_data() -> pd.DataFrame:
    return dl.load()

@st.cache_data
def load_squads() -> pd.DataFrame:
    return dl.load_squads()

@st.cache_data
def load_scorito() -> pd.DataFrame:
    try:
        return dl.load_scorito()
    except Exception as e:
        st.warning(f"Could not load Scorito prices: {e}")
        return pd.DataFrame()

df       = load_data()
squads   = load_squads()
scorito  = load_scorito()

if df.empty:
    st.warning("No data found. Run `python scraper.py` first.")
    st.stop()

# ── Session state ─────────────────────────────────────────────────────────────

if "team" not in st.session_state:
    st.session_state["team"] = []

# ── Sidebar ───────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("**Eredivisie Analytics**")
    st.divider()
    page = st.radio("", ["Explorer", "Team Builder", "Scorito Pool"], label_visibility="collapsed")
    st.divider()
    with st.expander("Data refresh"):
        if st.button("Refresh data"):
            load_data.clear()
            st.rerun()

# ── Header ────────────────────────────────────────────────────────────────────

st.title("Eredivisie Analytics")
seasons = sorted(df["season"].dropna().unique().tolist(), reverse=True)
comps   = sorted(df["competition"].dropna().unique().tolist())
st.caption(
    f"**{len(df):,}** player-match records across **{df['player'].nunique():,}** players "
    f"({', '.join(seasons)})"
)
st.divider()

# ── Explorer ──────────────────────────────────────────────────────────────────

if page == "Explorer":
    query = st.text_input("Search player", placeholder="e.g. Brobbey")
    col1, col2 = st.columns(2)
    with col1:
        season_filter = st.multiselect("Season", seasons, default=seasons[:1])
    with col2:
        comp_filter = st.multiselect("Competition", comps, default=comps[:1])

    if query:
        matches = dl.search_players(df, query)
        if not matches:
            st.info("No players found.")
        else:
            player = st.selectbox("Select player", matches)
            pdata = dl.player_stats(df, player)
            if season_filter:
                pdata = pdata[pdata["season"].isin(season_filter)]
            if comp_filter:
                pdata = pdata[pdata["competition"].isin(comp_filter)]

            if pdata.empty:
                st.info("No data for selected filters.")
            else:
                c1, c2, c3, c4 = st.columns(4)
                c1.metric("Appearances", len(pdata))
                c2.metric("Goals",   int(pdata["goals"].sum()))
                c3.metric("Assists", int(pdata["assists"].sum()))
                c4.metric("xG",      f"{pdata['xg'].sum():.1f}")

                st.dataframe(
                    pdata[["date","competition","home_team","away_team","team",
                           "position","minutes","goals","assists","xg","xag",
                           "yellow_cards","red_cards"]]
                    .sort_values("date", ascending=False)
                    .reset_index(drop=True),
                    use_container_width=True
                )

# ── Team Builder ──────────────────────────────────────────────────────────────

elif page == "Team Builder":
    st.subheader("Build your Scorito team")
    st.info("Add players to your team to track their estimated Scorito points.")

    search = st.text_input("Add player")
    if search:
        candidates = dl.search_players(df, search)
        if candidates:
            pick = st.selectbox("Select", candidates)
            if st.button("Add to team"):
                if pick not in st.session_state["team"]:
                    st.session_state["team"].append(pick)
                    st.rerun()

    if st.session_state["team"]:
        st.markdown(f"**Your team ({len(st.session_state['team'])} players)**")
        for p in st.session_state["team"]:
            col_a, col_b = st.columns([6, 1])
            col_a.write(p)
            if col_b.button("✕", key=f"rm_{p}"):
                st.session_state["team"].remove(p)
                st.rerun()
    else:
        st.caption("No players added yet.")

# ── Scorito Pool ──────────────────────────────────────────────────────────────

elif page == "Scorito Pool":
    st.subheader("Scorito Pool — Points Analysis")
    st.info("Coming soon: pool scoring based on Scorito football rules.")
