"""Streamlit dashboard for the hospital readmissions analysis.

    streamlit run app/dashboard.py

Run src/run_analysis.py first.
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "reports" / "results"
DB = ROOT / "data" / "readmissions.duckdb"

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
OWNERSHIP_COLORS = {"Non-profit": BLUE, "For-profit": ORANGE, "Government": AQUA}
INK, INK_2, GRID = "#191919", "#666666", "#e6e6e6"

st.set_page_config(page_title="Hospital Readmissions", layout="wide")


@st.cache_data
def load(name: str) -> pd.DataFrame:
    return pd.read_csv(RESULTS / f"{name}.csv")


@st.cache_data
def query(sql: str) -> pd.DataFrame:
    with duckdb.connect(str(DB), read_only=True) as con:
        return con.execute(sql).df()


def style(fig: go.Figure, height: int = 380) -> go.Figure:
    fig.update_layout(
        height=height, margin=dict(l=10, r=10, t=40, b=10),
        plot_bgcolor="white", paper_bgcolor="white", font=dict(color=INK, size=13),
        legend=dict(orientation="h", y=1.08, x=0, font=dict(color=INK_2)),
        hoverlabel=dict(bgcolor="white", font_color=INK),
    )
    fig.update_xaxes(showgrid=False, linecolor=GRID, tickfont=dict(color=INK_2))
    fig.update_yaxes(gridcolor=GRID, zeroline=False, tickfont=dict(color=INK_2))
    return fig


source = (RESULTS / "DATA_SOURCE").read_text().strip() if (RESULTS / "DATA_SOURCE").exists() else ""
cond, state, own = load("02_by_condition"), load("03_by_state"), load("04_by_ownership")
vol, stars, tests = load("05_by_volume"), load("06_by_star_rating"), load("08_stat_tests")
hospitals = query("select * from hospital_summary")

st.title("Hospital 30-Day Readmissions (CMS HRRP)")
if source == "cms":
    st.caption("Real CMS Hospital Readmissions Reduction Program data.")
else:
    st.warning("Showing simulated sample data in the CMS layout. Run `make real` for real CMS data.")

st.markdown(
    "**Excess readmission ratio (ERR)** = a hospital's predicted readmission rate ÷ the rate "
    "expected for an average hospital with the same patients. Above 1 means more readmissions "
    "than expected, which triggers an HRRP payment reduction."
)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Hospitals scored", f"{len(hospitals):,}")
c2.metric("Hospitals with ERR > 1", f"{(hospitals.weighted_err > 1).mean() * 100:.1f}%")
c3.metric("Above expected on every condition",
          f"{len(load('07_watchlist')):,}", help="Scored on at least 4 conditions")
c4.metric("Total discharges", f"{int(hospitals.discharges.sum()):,}")

t_cond, t_state, t_own, t_vol, t_find = st.tabs(
    ["Conditions", "States", "Ownership & ratings", "Volume", "Find a hospital"]
)

with t_cond:
    d = cond.sort_values("avg_predicted_rate_pct")
    fig = px.bar(d, x="avg_predicted_rate_pct", y="condition", orientation="h",
                 hover_data=["hospitals", "median_err", "pct_above_expected"])
    fig.update_traces(marker_color=BLUE)
    fig.update_layout(title="Predicted 30-day readmission rate (%)", xaxis_title=None,
                      yaxis_title=None, bargap=0.35)
    st.plotly_chart(style(fig), width="stretch")
    st.dataframe(cond, hide_index=True, width="stretch")

with t_state:
    hide_small = st.checkbox("Hide states with fewer than 10 hospitals", value=True)
    d = state[~state.small_sample] if hide_small else state
    fig = px.choropleth(d, locations="state", locationmode="USA-states", scope="usa",
                        color="weighted_err", color_continuous_scale=["#00b894", "#efefef", "#f47230"],
                        color_continuous_midpoint=1.0,
                        hover_data=["hospitals", "discharges", "pct_rows_above_expected"])
    fig.update_layout(title="Discharge-weighted ERR by state (orange = worse than expected)",
                      coloraxis_colorbar=dict(title="ERR"))
    st.plotly_chart(style(fig, 480), width="stretch")
    st.dataframe(d, hide_index=True, width="stretch")

with t_own:
    left, right = st.columns(2)
    h = hospitals.dropna(subset=["ownership_group"])
    fig = px.box(h, x="ownership_group", y="weighted_err", color="ownership_group",
                 color_discrete_map=OWNERSHIP_COLORS, points=False,
                 category_orders={"ownership_group": list(OWNERSHIP_COLORS)})
    fig.add_hline(y=1, line_dash="dot", line_color=INK_2)
    fig.update_layout(title="Hospital ERR by ownership", showlegend=False,
                      xaxis_title=None, yaxis_title=None)
    left.plotly_chart(style(fig), width="stretch")

    s = stars[stars.star_rating != "Not rated"]
    fig = px.bar(s, x="star_rating", y="pct_hospitals_above_1", hover_data=["hospitals", "median_err"])
    fig.update_traces(marker_color=BLUE)
    fig.update_layout(title="Share of hospitals with ERR > 1, by overall star rating (%)",
                      xaxis_title="Stars", yaxis_title=None, bargap=0.35)
    right.plotly_chart(style(fig), width="stretch")

    st.subheader("Statistical tests")
    st.dataframe(
        tests[["question", "test", "p_value", "effect_size", "effect_measure", "detail"]],
        hide_index=True, width="stretch",
    )

with t_vol:
    fig = px.scatter(hospitals, x="discharges", y="weighted_err", log_x=True, opacity=0.35,
                     hover_data=["facility_name", "state"])
    fig.update_traces(marker=dict(color=BLUE, size=8))
    fig.add_hline(y=1, line_dash="dot", line_color=INK_2)
    fig.update_layout(title="ERR vs total discharges (log scale)", xaxis_title="Discharges",
                      yaxis_title=None)
    st.plotly_chart(style(fig, 440), width="stretch")
    st.caption("Small hospitals cluster near 1.0: CMS's model pulls noisy small-sample results "
               "toward the average, so extreme values come mostly from large hospitals.")
    st.dataframe(vol, hide_index=True, width="stretch")

with t_find:
    name = st.text_input("Search by hospital name or Facility ID")
    states = ["All"] + sorted(hospitals.state.dropna().unique())
    pick = st.selectbox("State", states)
    d = hospitals
    if pick != "All":
        d = d[d.state == pick]
    if name:
        d = d[d.facility_name.str.contains(name, case=False) | d.facility_id.str.contains(name)]
    st.dataframe(d.sort_values("weighted_err", ascending=False), hide_index=True, width="stretch")
